"""Chronological calibration comparison with isolated final evaluation."""

import numpy as np
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    log_loss,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline

from darwin.baseline import preprocessing, select_threshold
from darwin.data import CATEGORICAL, NUMERIC, generate
from darwin.streaming import calibration

FEATURES = NUMERIC + CATEGORICAL


def calibration_experiment(seed, data=None):
    if data is None:
        data = generate(16000, 0.05, seed, 1, signal="moderate")
    spans = ((0, 5000), (5000, 8000), (8000, 11000), (11000, 16000))
    partitions = []
    for start, end in spans:
        part = data.iloc[start:end]
        cutoff = part.timestamp.max()
        partitions.append(part[part.label_available_at <= cutoff])
    train, cal, threshold, final = partitions
    if min(len(x) for x in partitions) < 500 or any(x.fraud.nunique() != 2 for x in partitions):
        raise ValueError("insufficient calibration evidence")
    models = {
        "weighted": LogisticRegression(class_weight="balanced", random_state=seed, max_iter=1000),
        "unweighted": LogisticRegression(random_state=seed, max_iter=1000),
        "forest": RandomForestClassifier(
            n_estimators=50, class_weight="balanced", random_state=seed, n_jobs=1
        ),
        "prevalence": DummyClassifier(strategy="prior"),
    }
    predictions = {}
    chosen = {}
    reference = float(train.fraud.mean())
    for name, model in models.items():
        pipe = Pipeline([("prep", preprocessing("synthetic")), ("model", model)])
        pipe.fit(train[FEATURES], train.fraud)
        cal_p = pipe.predict_proba(cal[FEATURES])[:, 1]
        val_p = pipe.predict_proba(threshold[FEATURES])[:, 1]
        test_p = pipe.predict_proba(final[FEATURES])[:, 1]
        predictions[name] = (val_p, test_p)
        if name == "weighted":

            def logit(x):
                x = np.clip(x, 1e-6, 1 - 1e-6)
                return np.log(x / (1 - x)).reshape(-1, 1)

            calibrator = LogisticRegression(random_state=seed).fit(logit(cal_p), cal.fraud)
            predictions["weighted_sigmoid"] = (
                calibrator.predict_proba(logit(val_p))[:, 1],
                calibrator.predict_proba(logit(test_p))[:, 1],
            )
    ref_brier = brier_score_loss(final.fraud, np.full(len(final), reference))
    for name, (val_p, test_p) in predictions.items():
        choice = select_threshold(threshold.fraud, val_p)
        t = choice["threshold"]
        labels = final.fraud.to_numpy()
        reliability = calibration(
            [
                {"label": int(y), "probability": float(p)}
                for y, p in zip(labels, test_p, strict=True)
            ]
        )
        chosen[name] = {
            "auc": float(roc_auc_score(labels, test_p)),
            "ap": float(average_precision_score(labels, test_p)),
            "brier": float(brier_score_loss(labels, test_p)),
            "brier_skill": float(1 - brier_score_loss(labels, test_p) / ref_brier),
            "log_loss": float(log_loss(labels, test_p, labels=[0, 1])),
            "ece": reliability["ece"],
            "reliability_bins": reliability["bins"],
            "threshold": choice,
            "precision": float(precision_score(labels, test_p >= t, zero_division=0)),
            "recall": float(recall_score(labels, test_p >= t, zero_division=0)),
        }
    return {
        "seed": seed,
        "reference_prevalence": reference,
        "partition_counts": [len(x) for x in partitions],
        "metrics": chosen,
        "protocol": (
            "train/calibration/threshold/evaluation chronological; "
            "labels available by respective cutoffs"
        ),
    }
