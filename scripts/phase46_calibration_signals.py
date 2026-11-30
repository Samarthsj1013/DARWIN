"""Development-only calibrated versus uncalibrated loss-monitoring comparison."""

import hashlib
import json
import time
import uuid
from pathlib import Path

import numpy as np
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from darwin.baseline import preprocessing
from darwin.data import CATEGORICAL, NUMERIC
from darwin.detectors import Sequential
from darwin.scenarios import Scenario, make_scenario


def logit(values):
    x = np.clip(values, 1e-6, 1 - 1e-6)
    return np.log(x / (1 - x)).reshape(-1, 1)


def run(name, seed):
    pattern, mechanism = {
        "stationary": ("stationary", "none"),
        "concept": ("sudden", "concept"),
        "covariate": ("sudden", "covariate"),
    }[name]
    spec = Scenario(
        name=name,
        seed=seed,
        pattern=pattern,
        mechanism=mechanism,
        train_size=6000,
        validation_size=2000,
        evaluation_size=5000,
        onset=2500,
        duration=750,
        label_delay_hours=1,
    )
    data, _ = make_scenario(spec)
    features = NUMERIC + CATEGORICAL
    train = data.iloc[:6000]
    cal = data.iloc[6000:7000]
    val = data.iloc[7000:8000]
    test = data.iloc[8000:]
    train = train[train.label_available_at <= train.timestamp.max()]
    cal = cal[cal.label_available_at <= cal.timestamp.max()]
    val = val[val.label_available_at <= val.timestamp.max()]
    test = test[test.label_available_at <= test.timestamp.max()]
    probabilities = {}
    for name_model, weights in [("weighted", "balanced"), ("unweighted", None)]:
        model = Pipeline(
            [
                ("prep", preprocessing("synthetic")),
                (
                    "model",
                    LogisticRegression(class_weight=weights, max_iter=1000, random_state=seed),
                ),
            ]
        )
        model.fit(train[features], train.fraud)
        p = model.predict_proba(test[features])[:, 1]
        probabilities[name_model] = p
        if name_model == "weighted":
            p_cal = model.predict_proba(cal[features])[:, 1]
            calibrator = LogisticRegression(random_state=seed).fit(logit(p_cal), cal.fraud)
            probabilities["weighted_sigmoid"] = calibrator.predict_proba(logit(p))[:, 1]
    rows = {}
    start = test.timestamp.min()
    for model_name, p in probabilities.items():
        detector = Sequential("adwin", "brier", "performance")
        alarms = []
        losses = (test.fraud.to_numpy() - p) ** 2
        for value, arrival in zip(losses, test.label_available_at, strict=True):
            evidence = detector.update(value, arrival.isoformat())
            if evidence.state == "detection":
                alarms.append(int((arrival - start).total_seconds() // 60))
        rows[model_name] = {
            "brier": float(losses.mean()),
            "alarms": alarms,
            "first_alarm_at_or_after_onset": next((a for a in alarms if a >= spec.onset), None),
        }
    return {
        "scenario": name,
        "seed": seed,
        "calibration_n": len(cal),
        "threshold_n": len(val),
        "evaluation_n": len(test),
        "evaluation_positive": int(test.fraud.sum()),
        "models": rows,
    }


def main():
    paths = sorted(Path("src/darwin").rglob("*.py")) + [
        Path(__file__),
        Path("requirements-lock.txt"),
    ]

    def fingerprint():
        return {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}

    before = fingerprint()
    out = Path("artifacts/outputs") / ("phase46-calibration-signal-" + uuid.uuid4().hex)
    out.mkdir()
    start = time.perf_counter()
    rows = [
        run(name, seed)
        for name in ("stationary", "concept", "covariate")
        for seed in (701, 702, 703)
    ]
    after = fingerprint()
    (out / "results.json").write_text(
        json.dumps(
            {
                "rows": rows,
                "source_before": before,
                "source_after": after,
                "lineage_valid": before == after,
                "runtime_seconds": time.perf_counter() - start,
            },
            indent=2,
        ),
        encoding="utf-8",
    )
    print("RESULT", out, "LINEAGE_VALID", before == after, flush=True)
    if before != after:
        raise RuntimeError("source changed")


if __name__ == "__main__":
    main()
