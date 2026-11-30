"""Train on eligible historical labels, select on validation, replay frozen model."""

import argparse
import hashlib
import json
import time
import tracemalloc
import uuid
from dataclasses import asdict
from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score
from sklearn.pipeline import Pipeline

from darwin.baseline import preprocessing, select_threshold
from darwin.core.diagnostics import environment_info
from darwin.data import CATEGORICAL, NUMERIC
from darwin.scenarios import Scenario, make_scenario
from darwin.streaming import Replay, cohort_metrics

FEATURES = NUMERIC + CATEGORICAL


def choose_champion(data, config):
    train_raw = data.iloc[: config.train_size]
    val_raw = data.iloc[config.train_size : config.train_size + config.validation_size]
    train_cutoff = train_raw.timestamp.max()
    validation_cutoff = val_raw.timestamp.max()
    train = train_raw[train_raw.label_available_at <= train_cutoff]
    val = val_raw[val_raw.label_available_at <= validation_cutoff]
    if (
        train.fraud.nunique() != 2
        or len(val) < 500
        or val.fraud.sum() < 30
        or (val.fraud == 0).sum() < 100
    ):
        raise ValueError("insufficient independent training or validation evidence")
    models = {
        "dummy": DummyClassifier(strategy="prior"),
        "logistic": LogisticRegression(
            class_weight="balanced", max_iter=1000, random_state=config.seed
        ),
        "forest": RandomForestClassifier(
            n_estimators=50, class_weight="balanced", random_state=config.seed, n_jobs=1
        ),
    }
    fitted = {}
    scores = {}
    for name, estimator in models.items():
        pipe = Pipeline([("preprocess", preprocessing("synthetic")), ("model", estimator)])
        pipe.fit(train[FEATURES], train.fraud)
        scores[name] = float(
            average_precision_score(val.fraud, pipe.predict_proba(val[FEATURES])[:, 1])
        )
        fitted[name] = pipe
    champion = max(models, key=lambda name: scores[name])
    selected = select_threshold(val.fraud, fitted[champion].predict_proba(val[FEATURES])[:, 1])
    if selected["status"] != "selected":
        raise ValueError("insufficient threshold evidence")
    identity = hashlib.sha256(
        (champion + str(config.seed) + train[FEATURES + ["fraud"]].to_csv(index=False)).encode()
    ).hexdigest()[:16]
    return fitted[champion], {
        "model_id": champion,
        "model_version": identity,
        "validation_average_precision": scores,
        "threshold_selection": selected,
        "train_eligible": len(train),
        "validation_eligible": len(val),
        "training_cutoff": train_cutoff.isoformat(),
        "validation_cutoff": validation_cutoff.isoformat(),
    }


def json_default(value):
    if isinstance(value, (pd.Timestamp,)):
        return value.isoformat()
    if isinstance(value, np.generic):
        return value.item()
    raise TypeError(type(value).__name__)


def execute(config, output="artifacts/outputs"):
    started = time.perf_counter()
    tracemalloc.start()
    run = Path(output) / ("phase3-" + uuid.uuid4().hex)
    run.mkdir(parents=True, exist_ok=False)

    def save(name, obj):
        (run / name).write_text(
            json.dumps(obj, default=json_default, indent=2, allow_nan=False), encoding="utf-8"
        )

    save("scenario.json", asdict(config))
    replay = None
    try:
        data, oracle = make_scenario(config)
        model, meta = choose_champion(data, config)
        evaluation = data.iloc[config.train_size + config.validation_size :].copy()
        tx = evaluation[["transaction_id", "timestamp", *FEATURES]].copy()
        labels = evaluation[["transaction_id", "fraud", "label_available_at"]].copy()
        replay = Replay(
            model,
            meta["model_id"],
            meta["threshold_selection"]["threshold"],
            tx.timestamp.min(),
            tx.timestamp.max(),
            interval_minutes=config.monitoring_every,
            model_version=meta["model_version"],
            window_count=config.window_count,
            window_hours=config.window_hours,
        )
        replay.run(tx, labels)
        pred = pd.DataFrame(
            [{k: v for k, v in x.items() if k != "features"} for x in replay.predictions.values()]
        )
        pred.to_csv(run / "predictions.csv", index=False)
        labels.to_csv(run / "label_availability.csv", index=False)
        # Runtime ledger has no scenario ground truth or unavailable labels.
        with (run / "ledger.jsonl").open("x", encoding="utf-8") as stream:
            for event in replay.ledger:
                stream.write(json.dumps(event, default=json_default) + "\n")
        save("monitoring.json", replay.snapshots)
        pd.DataFrame(
            [
                {
                    "evaluation_time": x["evaluation_time"],
                    "observed": x["observed"],
                    "labels_received": x["labels_received"],
                    "event_n": x["event_cohort"]["n"],
                    "arrival_n": x["arrival_cohort"]["n"],
                    "mean_probability": x["event_count_window"]["probability_mean"],
                }
                for x in replay.snapshots
            ]
        ).to_csv(run / "monitoring.csv", index=False)
        save("ground_truth.json", oracle)
        save("model_metadata.json", meta)
        merged = pred.merge(
            evaluation[["transaction_id", "fraud", "amount"]],
            on="transaction_id",
            validate="one_to_one",
        )

        def evaluate(frame):
            return cohort_metrics(
                [
                    {"label": int(r.fraud), "probability": float(r.probability)}
                    for r in frame.itertuples()
                ],
                meta["threshold_selection"]["threshold"],
            )

        pre = merged.iloc[: config.onset]
        post = merged.iloc[config.onset :]
        _, peak = tracemalloc.get_traced_memory()
        elapsed = time.perf_counter() - started
        summary = {
            "scenario": config.name,
            "seed": config.seed,
            "model": meta,
            "observed": len(pred),
            "labels_received": len(replay.received),
            "pending": sum(pd.notna(x) and x > replay.end for x in labels.label_available_at),
            "permanently_missing": int(labels.label_available_at.isna().sum()),
            "online_final": replay.snapshots[-1],
            "online_all_received": cohort_metrics(
                list(replay.received.values()), meta["threshold_selection"]["threshold"]
            ),
            "retrospective_all": evaluate(merged),
            "retrospective_pre": evaluate(pre),
            "retrospective_post": evaluate(post),
            "pre_feature_amount_mean": float(pre.amount.mean()) if len(pre) else None,
            "post_feature_amount_mean": float(post.amount.mean()) if len(post) else None,
            "pre_probability_mean": float(pre.probability.mean()) if len(pre) else None,
            "post_probability_mean": float(post.probability.mean()) if len(post) else None,
            "runtime_seconds": elapsed,
            "peak_python_bytes": peak,
            "environment": environment_info(),
        }
        save("summary.json", summary)
        return run, summary
    except Exception as exc:
        save("failure.json", {"type": type(exc).__name__, "error": str(exc)})
        ledger_path = run / "ledger.jsonl"
        if not ledger_path.exists():
            with ledger_path.open("x", encoding="utf-8") as stream:
                if replay is not None:
                    for event in replay.ledger:
                        stream.write(json.dumps(event, default=json_default) + "\n")
        with ledger_path.open("a", encoding="utf-8") as stream:
            stream.write(json.dumps({"kind": "experiment_failure", "error": str(exc)}) + "\n")
        raise
    finally:
        tracemalloc.stop()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("scenario")
    parser.add_argument("--output", default="artifacts/outputs")
    args = parser.parse_args()
    config = Scenario(**json.loads(Path(args.scenario).read_text(encoding="utf-8")))
    path, _ = execute(config, args.output)
    print(path)


if __name__ == "__main__":
    main()
