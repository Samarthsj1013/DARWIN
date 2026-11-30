"""Prespecified stationary development audit and held-out seed comparison."""

import json
import uuid
from pathlib import Path

import numpy as np
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_selection import mutual_info_classif
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import Pipeline

from darwin.baseline import experiment, metrics, preprocessing, select_threshold
from darwin.data import CATEGORICAL, NUMERIC, chronological_split, generate


def feature_audit(df):
    result = {
        "prevalence": float(df.fraud.mean()),
        "class_means": df.groupby("fraud")[NUMERIC].mean().to_dict(),
        "correlation": df[NUMERIC + ["fraud"]].corr().to_dict(),
        "mutual_information": dict(
            zip(
                NUMERIC,
                map(float, mutual_info_classif(df[NUMERIC], df.fraud, random_state=100)),
                strict=True,
            )
        ),
        "univariate_auc": {c: float(roc_auc_score(df.fraud, df[c])) for c in NUMERIC},
        "categories": {
            c: df.groupby(c).fraud.agg(["mean", "count"]).to_dict("index") for c in CATEGORICAL
        },
    }
    split = chronological_split(df)
    cols = NUMERIC + CATEGORICAL
    model = Pipeline(
        [
            ("prep", preprocessing("synthetic")),
            (
                "model",
                RandomForestClassifier(
                    n_estimators=40, random_state=100, n_jobs=1, class_weight="balanced"
                ),
            ),
        ]
    )
    model.fit(split.train[cols], split.train.fraud)
    result["validation_permutation_importance_auc"] = dict(
        zip(
            cols,
            map(
                float,
                permutation_importance(
                    model,
                    split.validation[cols],
                    split.validation.fraud,
                    scoring="roc_auc",
                    n_repeats=2,
                    random_state=100,
                    n_jobs=1,
                ).importances_mean,
            ),
            strict=True,
        )
    )
    return result


def counts(df, split):
    import pandas as pd

    c1 = pd.Timestamp(split.cutoffs["train"])
    c2 = pd.Timestamp(split.cutoffs["validation"])
    output = {}
    for name, part, cutoff in (
        ("train", df[df.timestamp <= c1], c1),
        ("validation", df[(df.timestamp > c1) & (df.timestamp <= c2)], c2),
    ):
        available = part[part.label_available_at <= cutoff]
        unavailable = part[part.label_available_at > cutoff]

        def stats(x):
            return {
                "n": len(x),
                "positive": int(x.fraud.sum()),
                "prevalence": float(x.fraud.mean()) if len(x) else None,
            }

        output[name] = {
            "eligible": stats(available),
            "unavailable_retrospective": stats(unavailable),
        }
    output["test"] = {
        "retrospective": {
            "n": len(split.test),
            "positive": int(split.test.fraud.sum()),
            "prevalence": float(split.test.fraud.mean()),
        }
    }
    return output


def run():
    root = Path("artifacts/outputs") / ("phase25-" + uuid.uuid4().hex)
    root.mkdir(parents=True)
    result = {
        "design": {
            "development_seed": 100,
            "evaluation_seeds": [101, 102, 103, 104, 105],
            "size": 20000,
            "prevalence": 0.05,
            "delay_hours": 12,
            "interval_minutes": 1,
            "forest_trees": 50,
            "threshold_policy": (
                "default F1; >=500 total, >=30 positive, >=100 negative; otherwise 0.5"
            ),
        },
        "audit": {},
        "experiments": [],
        "sensitivity": [],
    }
    dev = generate(50000, 0.05, 100, 12, signal="legacy")
    result["audit"]["legacy_development_seed100"] = feature_audit(dev)
    for seed in result["design"]["evaluation_seeds"]:
        for signal in ("legacy", "moderate", "shuffled"):
            df = generate(
                20000, 0.05, seed, 12, signal="legacy" if signal == "legacy" else "moderate"
            )
            if signal == "shuffled":
                # Global permutation is a retrospective synthetic null, not a production process.
                df["fraud"] = np.random.default_rng(9000 + seed).permutation(df.fraud.to_numpy())
            split = chronological_split(df)
            run_path, report = experiment(
                df,
                "synthetic",
                root,
                seed=seed,
                provenance={
                    "generator": signal,
                    "generation_seed": seed,
                    "size": 20000,
                    "prevalence_target": 0.05,
                    "delay_hours": 12,
                    "interval_minutes": 1,
                },
                model_params={"forest": {"n_estimators": 50}},
            )
            result["experiments"].append(
                {
                    "seed": seed,
                    "signal": signal,
                    "run": str(run_path),
                    "counts": counts(df, split),
                    "models": report["models"],
                }
            )
            print(f"completed seed {seed}, {signal}", flush=True)
    # Development sensitivity: vary size, delay and frequency, fitting logistic only.
    for size, delay, interval in [
        (5000, 0, 1),
        (5000, 1, 1),
        (5000, 6, 1),
        (5000, 12, 1),
        (20000, 12, 1),
        (20000, 24, 1),
        (50000, 12, 1),
        (20000, 12, 0.25),
    ]:
        df = generate(size, 0.05, 110, delay, signal="moderate", interval_minutes=interval)
        split = chronological_split(df)
        cols = NUMERIC + CATEGORICAL
        model = Pipeline(
            [
                ("prep", preprocessing("synthetic")),
                (
                    "model",
                    LogisticRegression(class_weight="balanced", random_state=110, max_iter=1000),
                ),
            ]
        )
        model.fit(split.train[cols], split.train.fraud)
        prob = model.predict_proba(split.validation[cols])[:, 1] if len(split.validation) else []
        choice = select_threshold(split.validation.fraud, prob)
        test = metrics(
            split.test.fraud, model.predict_proba(split.test[cols])[:, 1], choice["threshold"]
        )
        result["sensitivity"].append(
            {
                "size": size,
                "delay_hours": delay,
                "interval_minutes": interval,
                "duration_hours": (size - 1) * interval / 60,
                "counts": counts(df, split),
                "threshold": choice,
                "test": test,
            }
        )
        print(f"sensitivity {size}, {delay}, {interval}", flush=True)
    (root / "audit.json").write_text(
        json.dumps(result, indent=2, allow_nan=False), encoding="utf-8"
    )
    print("AUDIT_RESULT", root / "audit.json", flush=True)


if __name__ == "__main__":
    run()
