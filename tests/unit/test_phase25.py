import numpy as np
import pytest
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import roc_auc_score
from sklearn.pipeline import Pipeline

from darwin.baseline import experiment, preprocessing, select_threshold
from darwin.data import CATEGORICAL, NUMERIC, chronological_split, generate


def test_generator_preserves_legacy_and_rejects_bad_configuration():
    legacy = generate(5000, 0.05, 42, 12, signal="legacy")
    assert int(legacy.fraud.sum()) == 255
    assert legacy.equals(generate(5000, 0.05, 42, 12, signal="legacy"))
    moderate = generate(5000, 0.05, 101, 12, signal="moderate")
    assert 0.03 < moderate.fraud.mean() < 0.07
    assert set(NUMERIC + CATEGORICAL).isdisjoint(
        {"fraud", "timestamp", "transaction_id", "label_available_at", "risk", "signal"}
    )
    assert not {"risk", "signal"}.intersection(moderate.columns)
    for kw in (
        {"signal": "wrong"},
        {"prevalence": float("nan")},
        {"delay_hours": -1},
        {"interval_minutes": 0},
    ):
        with pytest.raises(ValueError):
            generate(**kw)


def test_threshold_evidence_and_objectives():
    y = np.array([0, 0, 1, 1])
    p = np.array([0.1, 0.4, 0.6, 0.9])
    result = select_threshold(y, p)
    assert result["status"] == "insufficient_evidence" and result["threshold"] == 0.5
    for objective in ("f1", "recall_at_precision", "precision_at_recall", "cost"):
        result = select_threshold(
            y, p, objective=objective, minimum_total=4, minimum_positive=2, minimum_negative=2
        )
        assert result["status"] == "selected" and 0 <= result["threshold"] <= 1
    result = select_threshold(
        y,
        np.full(4, 0.5),
        objective="recall_at_precision",
        constraint=1,
        minimum_total=4,
        minimum_positive=2,
        minimum_negative=2,
    )
    assert result["status"] == "constraint_unsatisfied"
    with pytest.raises(ValueError):
        select_threshold(y, p, objective="invalid")


def test_shuffled_label_control():
    data = generate(6000, 0.1, 333, 0)
    data["fraud"] = np.random.default_rng(19).permutation(data.fraud.to_numpy())
    split = chronological_split(data)
    features = NUMERIC + CATEGORICAL
    model = Pipeline(
        [("prep", preprocessing("synthetic")), ("model", LogisticRegression(max_iter=1000))]
    )
    model.fit(split.train[features], split.train.fraud)
    auc = roc_auc_score(split.test.fraud, model.predict_proba(split.test[features])[:, 1])
    assert 0.42 < auc < 0.58


def test_unavailable_labels_do_not_change_predictions_or_selection(tmp_path):
    import pandas as pd

    data = generate(1200, 0.15, 222, 0.5)
    split = chronological_split(data)
    changed = data.copy()
    a = pd.Timestamp(split.cutoffs["train"])
    b = pd.Timestamp(split.cutoffs["validation"])
    mask = ((changed.timestamp <= a) & (changed.label_available_at > a)) | (
        (changed.timestamp > a) & (changed.timestamp <= b) & (changed.label_available_at > b)
    )
    changed.loc[mask, "fraud"] = 1 - changed.loc[mask, "fraud"]
    _, one = experiment(
        data,
        "synthetic",
        tmp_path,
        seed=222,
        model_params={"forest": {"n_estimators": 5}},
        threshold_policy={"minimum_total": 100, "minimum_positive": 5, "minimum_negative": 20},
    )
    _, two = experiment(
        changed,
        "synthetic",
        tmp_path,
        seed=222,
        model_params={"forest": {"n_estimators": 5}},
        threshold_policy={"minimum_total": 100, "minimum_positive": 5, "minimum_negative": 20},
    )
    for name in one["models"]:
        assert (
            one["models"][name]["threshold_selection"] == two["models"][name]["threshold_selection"]
        )
        assert (
            one["models"][name]["splits"]["test"]["confusion_matrix"]
            == two["models"][name]["splits"]["test"]["confusion_matrix"]
        )


def test_test_labels_cannot_gate_training_or_threshold_selection(tmp_path):
    data = generate(1000, 0.15, 54, 0)
    split = chronological_split(data)
    changed = data.copy()
    changed.loc[changed.timestamp >= split.test.timestamp.min(), "fraud"] = 0
    kwargs = {
        "model_params": {"forest": {"n_estimators": 5}},
        "threshold_policy": {"minimum_total": 100, "minimum_positive": 5, "minimum_negative": 20},
    }
    _, before = experiment(data, "synthetic", tmp_path, seed=54, **kwargs)
    _, after = experiment(changed, "synthetic", tmp_path, seed=54, **kwargs)
    for name in before["models"]:
        assert (
            before["models"][name]["threshold_selection"]
            == after["models"][name]["threshold_selection"]
        )
        assert after["models"][name]["splits"]["test"]["roc_auc"] is None
