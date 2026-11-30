"""Phase 4 offline experiments; detectors see only virtual-time events."""

import argparse
import hashlib
import io
import json
import time
import tracemalloc
import uuid
from dataclasses import asdict
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from darwin.core.diagnostics import environment_info
from darwin.data import CATEGORICAL, NUMERIC
from darwin.diagnosis import Monitor
from darwin.drift_benchmark import episodes, match_episodes, timestamp_to_index
from darwin.phase3 import choose_champion, json_default
from darwin.scenarios import Scenario, make_scenario
from darwin.streaming import Replay

FEATURES = NUMERIC + CATEGORICAL


class CachedScores:
    """Precomputed rowwise scores for a frozen sklearn pipeline, served in event order."""

    def __init__(self, scores):
        self.scores = iter(scores)

    def predict_proba(self, row):
        p = float(next(self.scores))
        return np.array([[1 - p, p]])


def execute(
    config, output="artifacts/outputs", quality=False, measure_memory=False, detector_config=None
):
    started = time.perf_counter()
    source_snapshot = {
        p.name: hashlib.sha256(p.read_bytes()).hexdigest() for p in Path("src/darwin").glob("*.py")
    }
    if measure_memory:
        tracemalloc.start()
    root = Path(output) / ("phase4-" + uuid.uuid4().hex)
    root.mkdir(parents=True, exist_ok=False)

    def save(filename, obj):
        (root / filename).write_text(
            json.dumps(obj, default=json_default, indent=2, allow_nan=False), encoding="utf-8"
        )

    try:
        data, truth = make_scenario(config)
        model, metadata = choose_champion(data, config)
        validation = data.iloc[config.train_size : config.train_size + config.validation_size]
        validation = validation[validation.label_available_at <= validation.timestamp.max()]
        reference_predictions = model.predict_proba(validation[FEATURES])[:, 1]
        reference_features = validation[FEATURES].to_dict("records")
        monitor = Monitor(
            reference_features,
            reference_predictions,
            validation.fraud,
            metadata["threshold_selection"]["threshold"],
            **(detector_config or {}),
        )
        monitor.reference_lineage.update(
            {
                "start": validation.timestamp.min().isoformat(),
                "end": validation.timestamp.max().isoformat(),
                "label_cutoff": metadata["validation_cutoff"],
            }
        )
        evaluation = data.iloc[config.train_size + config.validation_size :].copy()
        if quality:
            evaluation.loc[evaluation.index[config.onset :], "amount"] = np.nan
        transactions = evaluation[["transaction_id", "timestamp", *FEATURES]].copy()
        labels = evaluation[["transaction_id", "fraud", "label_available_at"]].copy()
        # The frozen pipeline is rowwise, without fitting or feedback, and may be batch-scored.
        # Only the current row's cached score is released at its virtual transaction time.
        score_start = time.perf_counter()
        scores = model.predict_proba(transactions[FEATURES])[:, 1]
        score_seconds = time.perf_counter() - score_start
        replay = Replay(
            CachedScores(scores),
            metadata["model_id"],
            metadata["threshold_selection"]["threshold"],
            transactions.timestamp.min(),
            transactions.timestamp.max(),
            interval_minutes=config.monitoring_every,
            model_version=metadata["model_version"],
            observer=monitor,
            window_count=500,
            window_hours=8,
        )
        replay.run(transactions, labels)
        incidents = monitor.incidents.history + (
            [monitor.incidents.active] if monitor.incidents.active else []
        )
        start = transactions.timestamp.min()
        end = len(transactions) - 1
        oracle_onsets = episodes(truth)

        def detector_alerts(predicate):
            return sorted(
                {
                    timestamp_to_index(e["timestamp"], start)
                    for e in monitor.observations
                    if e["state"] == "detection" and predicate(e)
                }
            )

        alternatives = {
            "ks_amount": detector_alerts(
                lambda e: e["detector"] == "ks" and e["signal"] == "amount"
            ),
            "ks_probability": detector_alerts(
                lambda e: e["detector"] == "ks" and e["signal"] == "probability"
            ),
            "adwin_probability": detector_alerts(
                lambda e: e["detector"] == "adwin" and e["signal"] == "probability"
            ),
            "aggregate": [timestamp_to_index(x["confirmed_at"], start) for x in incidents],
        }
        benchmarks = {
            k: match_episodes(oracle_onsets, v, end, horizon=1000) for k, v in alternatives.items()
        }
        for value in benchmarks.values():
            value["unmatched_per_hour"] = value["false_alarms"] / (len(transactions) / 60)
            delays = [
                m["delay_transactions"]
                for m in value["matches"]
                if m["delay_transactions"] is not None
            ]
            value["mean_delay_minutes"] = float(np.mean(delays)) if delays else None
        # Diagnosis comparison is descriptive; quality has separate oracle ground truth.
        expected = (
            "data quality issue"
            if quality
            else {
                "covariate": "suspected covariate shift",
                "concept": "suspected concept drift",
                "combined": "suspected combined shift",
                "prior": "observed prevalence shift",
            }.get(config.mechanism, "no detected change")
        )
        diagnoses = [
            {
                "incident_id": x["id"],
                "diagnosis": x.get("diagnosis", {}).get("classification"),
                "expected_illustrative": expected,
            }
            for x in incidents
        ]
        buffer = io.BytesIO()
        joblib.dump(model, buffer)
        train = data.iloc[: config.train_size]
        train = train[train.label_available_at <= train.timestamp.max()]
        metadata.update(
            {
                "training_dataset_sha256": hashlib.sha256(
                    train.to_csv(index=False).encode()
                ).hexdigest(),
                "feature_schema": {k: str(train[k].dtype) for k in FEATURES},
                "preprocessing": repr(model.named_steps["preprocess"]),
                "hyperparameters": model.named_steps["model"].get_params(),
                "random_seed": config.seed,
                "dependency_versions": environment_info(),
                "serialized_artifact_sha256": hashlib.sha256(buffer.getvalue()).hexdigest(),
                "source_sha256_at_run_start": source_snapshot,
            }
        )
        peak = tracemalloc.get_traced_memory()[1] if measure_memory else None
        duration = time.perf_counter() - started
        config_record = {
            "scenario": asdict(config),
            "detectors": {
                "reference": "fixed eligible validation",
                "window": 500,
                "snapshot_minutes": config.monitoring_every,
                "holm_alpha": 0.01,
                "confirmation": 2,
                "cooldown": 2,
            },
            "quality_anomaly": quality,
            "user_detector_config": detector_config or {},
            "warning": (
                "Batch-scored frozen model; detector inputs released at virtual event times; "
                "scoring latency is not online inference latency."
            ),
        }
        result = {
            "config": config_record,
            "model": metadata,
            "observed": len(replay.predictions),
            "received": len(replay.received),
            "benchmarks": benchmarks,
            "diagnoses": diagnoses,
            "diagnosis_comparison": {
                "incident_count": len(diagnoses),
                "correct_illustrative": sum(d["diagnosis"] == expected for d in diagnoses),
                "limitation": (
                    "last diagnosis versus scenario label; not causal or matched-only accuracy"
                ),
            },
            "insufficient_fraction": sum(
                x["diagnosis"]["classification"] == "insufficient evidence"
                for x in monitor.decisions
            )
            / len(monitor.decisions),
            "snapshot_count": len(monitor.decisions),
            "runtime_seconds": duration,
            "prediction_batch_seconds": score_seconds,
            "python_peak_bytes": peak,
            "detector_execution_seconds": monitor.elapsed_seconds,
        }
        save("config.json", config_record)
        save("model_metadata.json", metadata)
        save("observations.json", monitor.observations)
        save("incidents.json", incidents)
        save("diagnostics.json", monitor.decisions)
        save("monitoring.json", replay.snapshots)
        pd.DataFrame(
            [
                {
                    "evaluation_time": snap["evaluation_time"],
                    "observed": snap["observed"],
                    "labels_received": snap["labels_received"],
                    "event_labels": snap["event_cohort"]["n"],
                    "arrival_labels": snap["arrival_cohort"]["n"],
                    "mean_probability": snap["event_count_window"]["probability_mean"],
                }
                for snap in replay.snapshots
            ]
        ).to_csv(root / "monitoring.csv", index=False)
        save("benchmark.json", result)
        pd.DataFrame(
            [
                {
                    "method": name,
                    "episodes": value["episodes"],
                    "detected": value["detected"],
                    "missed": value["missed"],
                    "unmatched_alerts": value["false_alarms"],
                    "duplicates": value["duplicates"],
                    "precision": value["precision"],
                    "recall": value["recall"],
                    "f1": value["f1"],
                    "mean_delay_minutes": value["mean_delay_minutes"],
                }
                for name, value in benchmarks.items()
            ]
        ).to_csv(root / "benchmark.csv", index=False)
        save("ground_truth_evaluation_only.json", truth)
        return root, result
    except Exception as exc:
        save("failure.json", {"error": str(exc), "type": type(exc).__name__})
        raise
    finally:
        if measure_memory:
            tracemalloc.stop()


def main():
    parser = argparse.ArgumentParser()
    sub = parser.add_subparsers(dest="command", required=True)
    run = sub.add_parser("run")
    run.add_argument("scenario")
    run.add_argument("--output", default="artifacts/outputs")
    run.add_argument("--quality", action="store_true")
    run.add_argument(
        "--detector-config", help="JSON overrides for detector window/confirmation/cooldown"
    )
    show = sub.add_parser("incidents")
    show.add_argument("run_directory")
    show = sub.add_parser("benchmark")
    show.add_argument("run_directory")
    args = parser.parse_args()
    if args.command in {"incidents", "benchmark"}:
        filename = "incidents.json" if args.command == "incidents" else "benchmark.json"
        print((Path(args.run_directory) / filename).read_text(encoding="utf-8"))
        return
    config = Scenario(**json.loads(Path(args.scenario).read_text(encoding="utf-8")))
    detector_config = (
        json.loads(Path(args.detector_config).read_text(encoding="utf-8"))
        if args.detector_config
        else None
    )
    path, _ = execute(config, args.output, args.quality, detector_config=detector_config)
    print(path)


if __name__ == "__main__":
    main()
