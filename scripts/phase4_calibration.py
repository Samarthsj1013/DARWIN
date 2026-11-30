"""Exploratory class-weighting comparison; no calibration fit or test-based tuning."""

import json
from pathlib import Path
from uuid import uuid4

from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score
from sklearn.pipeline import Pipeline

from darwin.baseline import preprocessing
from darwin.data import CATEGORICAL, NUMERIC
from darwin.scenarios import Scenario, make_scenario


def main():
    config = Scenario(
        seed=303, train_size=6000, validation_size=2000, evaluation_size=5000, onset=2500
    )
    data, _ = make_scenario(config)
    train = data.iloc[: config.train_size]
    train = train[train.label_available_at <= train.timestamp.max()]
    test = data.iloc[config.train_size + config.validation_size :]
    features = NUMERIC + CATEGORICAL
    result = {
        "seed": 303,
        "protocol": (
            "stationary, same training rows, retrospective test; no calibration or tuning"
        ),
        "models": {},
    }
    for weight in (None, "balanced"):
        model = Pipeline(
            [
                ("prep", preprocessing("synthetic")),
                ("model", LogisticRegression(class_weight=weight, random_state=303, max_iter=1000)),
            ]
        )
        model.fit(train[features], train.fraud)
        probs = model.predict_proba(test[features])[:, 1]
        result["models"][str(weight)] = {
            "brier": brier_score_loss(test.fraud, probs),
            "roc_auc": roc_auc_score(test.fraud, probs),
            "average_precision": average_precision_score(test.fraud, probs),
            "mean_probability": float(probs.mean()),
            "prevalence": float(test.fraud.mean()),
        }
    path = Path("artifacts/outputs") / ("phase4-calibration-" + uuid4().hex)
    path.mkdir(parents=True, exist_ok=False)
    (path / "comparison.json").write_text(json.dumps(result, indent=2), encoding="utf-8")
    print(json.dumps(result, indent=2))
    print(path)


if __name__ == "__main__":
    main()
