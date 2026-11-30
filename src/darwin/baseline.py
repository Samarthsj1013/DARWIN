"""Static baseline training, evaluation, and explicitly trusted artifacts."""

import csv
import hashlib
import json
import time
import uuid
from pathlib import Path

import joblib
import numpy as np
from sklearn.compose import ColumnTransformer
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    accuracy_score,
    average_precision_score,
    brier_score_loss,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from darwin.core.diagnostics import environment_info
from darwin.data import CATEGORICAL, NUMERIC, ULB_FEATURES, chronological_split, validate


def preprocessing(kind):
    numeric = NUMERIC if kind == "synthetic" else ULB_FEATURES
    categorical = CATEGORICAL if kind == "synthetic" else []
    return ColumnTransformer(
        [
            (
                "numeric",
                Pipeline(
                    [("impute", SimpleImputer(strategy="median")), ("scale", StandardScaler())]
                ),
                numeric,
            ),
            (
                "categorical",
                Pipeline(
                    [
                        ("impute", SimpleImputer(strategy="most_frequent")),
                        ("encode", OneHotEncoder(handle_unknown="ignore")),
                    ]
                ),
                categorical,
            ),
        ]
    )


def metrics(y, probability, threshold):
    prediction = np.asarray(probability) >= threshold
    tn, fp, fn, tp = confusion_matrix(y, prediction, labels=[0, 1]).ravel()
    both = len(np.unique(y)) == 2
    return {
        "n": len(y),
        "positive": int(np.sum(y)),
        "prevalence": float(np.mean(y)),
        "accuracy": float(accuracy_score(y, prediction)),
        "balanced_accuracy": float((tp / (tp + fn) + tn / (tn + fp)) / 2) if both else None,
        "precision": float(precision_score(y, prediction, zero_division=0)) if tp + fp else None,
        "recall": float(recall_score(y, prediction, zero_division=0)) if tp + fn else None,
        "f1": float(f1_score(y, prediction, zero_division=0)) if (2 * tp + fp + fn) else None,
        "average_precision": float(average_precision_score(y, probability)) if both else None,
        "roc_auc": float(roc_auc_score(y, probability)) if both else None,
        "confusion_matrix": [[int(tn), int(fp)], [int(fn), int(tp)]],
        "false_positive_rate": float(fp / (fp + tn)) if fp + tn else None,
        "false_negative_rate": float(fn / (fn + tp)) if fn + tp else None,
        "brier": float(brier_score_loss(y, probability)),
    }


def select_threshold(
    y,
    prob,
    objective="f1",
    minimum_total=500,
    minimum_positive=30,
    minimum_negative=100,
    fallback=0.5,
    constraint=0.5,
    false_positive_cost=1.0,
    false_negative_cost=10.0,
):
    """Choose using eligible validation labels only; report when evidence is insufficient."""
    if objective not in {"f1", "recall_at_precision", "precision_at_recall", "cost"}:
        raise ValueError("unknown threshold objective")
    if (
        min(minimum_total, minimum_positive, minimum_negative) < 1
        or not 0 <= fallback <= 1
        or not 0 <= constraint <= 1
        or false_positive_cost < 0
        or false_negative_cost < 0
    ):
        raise ValueError("invalid threshold policy")
    y = np.asarray(y)
    prob = np.asarray(prob)
    if len(y) != len(prob):
        raise ValueError("labels and probabilities have different lengths")
    positive = int(np.sum(y == 1))
    negative = int(np.sum(y == 0))
    info = {"n": len(y), "positive": positive, "negative": negative, "objective": objective}
    if len(y) < minimum_total or positive < minimum_positive or negative < minimum_negative:
        return {**info, "status": "insufficient_evidence", "threshold": fallback}
    candidates = np.linspace(0, 1, 101)
    choices = []
    for threshold in candidates:
        pred = prob >= threshold
        tp = int(np.sum(pred & (y == 1)))
        fp = int(np.sum(pred & (y == 0)))
        fn = positive - tp
        precision = tp / (tp + fp) if tp + fp else 0
        recall = tp / positive if positive else 0
        f1 = 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0
        if objective == "recall_at_precision" and precision < constraint:
            continue
        if objective == "precision_at_recall" and recall < constraint:
            continue
        score = {
            "f1": f1,
            "recall_at_precision": recall,
            "precision_at_recall": precision,
            "cost": -(false_positive_cost * fp + false_negative_cost * fn) / len(y),
        }[objective]
        choices.append((score, float(threshold)))
    if not choices:
        return {**info, "status": "constraint_unsatisfied", "threshold": fallback}
    score, threshold = max(choices, key=lambda item: (item[0], -item[1]))
    return {**info, "status": "selected", "threshold": threshold, "validation_objective": score}


def threshold_for(y, prob):
    """Backwards-compatible threshold helper with evidence requirements."""
    return select_threshold(y, prob)["threshold"]


def experiment(
    df,
    kind,
    output_root,
    seed=42,
    provenance=None,
    model_params=None,
    train_fraction=0.6,
    validation_fraction=0.2,
    fixed_threshold=None,
    threshold_policy=None,
):
    threshold_policy = threshold_policy or {}
    validate(df, kind, min_per_class=0)
    splits = chronological_split(df, train_fraction, validation_fraction)
    if fixed_threshold is not None and not 0 <= fixed_threshold <= 1:
        raise ValueError("threshold must be between 0 and 1")
    output_root = Path(output_root)
    output_root.mkdir(parents=True, exist_ok=True)
    run = output_root / uuid.uuid4().hex
    run.mkdir(exist_ok=False)
    features = (NUMERIC + CATEGORICAL) if kind == "synthetic" else ULB_FEATURES
    models = {
        "dummy": DummyClassifier(strategy="prior"),
        "logistic": LogisticRegression(class_weight="balanced", random_state=seed, max_iter=1000),
        "forest": RandomForestClassifier(
            n_estimators=100, class_weight="balanced", random_state=seed, n_jobs=1
        ),
    }
    model_params = model_params or {}
    for name, params in model_params.items():
        if name not in models:
            raise ValueError(f"unknown model {name}")
        models[name].set_params(**params)
    fingerprint = hashlib.sha256(
        df.to_csv(index=False, date_format="%Y-%m-%dT%H:%M:%S.%f%z").encode()
    ).hexdigest()
    report = {
        "experiment_id": run.name,
        "dataset_kind": kind,
        "provenance": provenance or {},
        "dataset_sha256_canonical_csv": fingerprint,
        "seed": seed,
        "features": features,
        "feature_schema": {key: str(df[key].dtype) for key in features},
        "config": {
            "train_fraction": train_fraction,
            "validation_fraction": validation_fraction,
            "fixed_threshold": fixed_threshold,
            "model_params": model_params,
            "threshold_policy": threshold_policy,
        },
        "time_boundaries": {
            name: {
                "start": part.timestamp.min().isoformat() if len(part) else None,
                "end": part.timestamp.max().isoformat() if len(part) else None,
            }
            for name, part in (
                ("train", splits.train),
                ("validation", splits.validation),
                ("test", splits.test),
            )
        },
        "preprocessing": (
            "median imputation and standard scaling; categorical "
            "most-frequent imputation and one-hot encoding"
        ),
        "cutoffs": splits.cutoffs,
        "label_counts": splits.counts,
        "environment": environment_info(),
        "models": {},
    }
    for name, model in models.items():
        pipe = Pipeline([("preprocess", preprocessing(kind)), ("model", model)])
        start = time.perf_counter()
        pipe.fit(splits.train[features], splits.train.fraud)
        duration = time.perf_counter() - start
        val_prob = (
            pipe.predict_proba(splits.validation[features])[:, 1]
            if len(splits.validation)
            else np.array([])
        )
        selection = (
            select_threshold(splits.validation.fraud, val_prob, **threshold_policy)
            if fixed_threshold is None
            else {"status": "fixed", "threshold": fixed_threshold}
        )
        threshold = selection["threshold"]
        entries = {}
        for split_name, part in (
            ("train", splits.train),
            ("validation", splits.validation),
            ("test", splits.test),
        ):
            if part.empty:
                entries[split_name] = {"n": 0, "status": "no_eligible_labels"}
                continue
            start = time.perf_counter()
            prob = pipe.predict_proba(part[features])[:, 1]
            elapsed = time.perf_counter() - start
            entries[split_name] = metrics(part.fraud, prob, threshold)
            entries[split_name]["inference_seconds_per_row"] = elapsed / len(part)
        report["models"][name] = {
            "threshold": threshold,
            "threshold_selection": selection,
            "training_seconds": duration,
            "parameters": model.get_params(),
            "splits": entries,
        }
        joblib.dump(pipe, run / f"{name}.joblib")
    (run / "report.json").write_text(
        json.dumps(report, indent=2, allow_nan=False), encoding="utf-8"
    )
    with (run / "metrics.csv").open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=[
                "model",
                "split",
                "n",
                "positive",
                "prevalence",
                "precision",
                "recall",
                "f1",
                "average_precision",
                "roc_auc",
                "accuracy",
                "balanced_accuracy",
                "false_positive_rate",
                "false_negative_rate",
                "brier",
                "inference_seconds_per_row",
            ],
        )
        writer.writeheader()
        for name, details in report["models"].items():
            for split, vals in details["splits"].items():
                writer.writerow(
                    {
                        k: v
                        for k, v in {"model": name, "split": split, **vals}.items()
                        if k in writer.fieldnames
                    }
                )
    return run, report
