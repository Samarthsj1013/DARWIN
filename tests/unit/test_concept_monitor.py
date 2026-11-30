"""Regression checks for supervised monitoring and observable evidence."""

from types import SimpleNamespace

import numpy as np
import pytest

from darwin.concept_monitor import DualMonitor, conditional_comparison, loss_signals
from darwin.reliability import ReliabilityMonitor


def test_losses_and_clipping():
    result = loss_signals(1, 0.2, 0.5)
    assert result["signed_residual"] == pytest.approx(0.8)
    assert result["absolute_residual"] == pytest.approx(0.8)
    assert result["brier"] == pytest.approx(0.64)
    assert result["error"] == result["fraud_error"] == 1
    assert result["legitimate_error"] is None
    assert np.isfinite(loss_signals(1, 0.0, 0.5)["log_loss"])
    assert np.isfinite(loss_signals(0, 1.0, 0.5)["log_loss"])
    with pytest.raises(ValueError):
        loss_signals(1, -0.1, 0.5)


def _cohort(high_positives):
    return [{"probability": 0.1, "label": int(i < 30)} for i in range(1000)] + [
        {"probability": 0.9, "label": int(i < high_positives)} for i in range(1000)
    ]


def test_conditional_evidence_with_unchanged_score_distribution():
    reference = _cohort(70)
    current = _cohort(200)
    result = conditional_comparison(reference, current)
    assert [r["probability"] for r in reference] == [r["probability"] for r in current]
    assert result["status"] == "adequate" and result["changed"]
    assert not conditional_comparison(reference, reference)["changed"]
    assert conditional_comparison(reference, current[:20])["status"] == "insufficient"
    assert not conditional_comparison(reference, current[:20])["changed"]


def test_supervised_arrival_uses_immutable_prediction(monkeypatch):
    instance = object.__new__(DualMonitor)
    instance.original_predictions = {
        "one": {"probability": 0.2, "threshold": 0.5, "model_id": "m", "model_version": "v1"}
    }
    instance.supervised_signals = []
    instance.loss_alerts = []

    class Detector:
        def update(self, value, timestamp):
            return SimpleNamespace(state="normal")

    instance.loss_adwin = Detector()
    monkeypatch.setattr(ReliabilityMonitor, "on_label", lambda self, record: None)
    import pandas as pd

    row = {
        "transaction_id": "one",
        "probability": 0.2,
        "threshold": 0.5,
        "model_id": "m",
        "model_version": "v1",
        "label": 1,
        "label_time": pd.Timestamp("2020-01-01", tz="UTC"),
    }
    assert not instance.supervised_signals
    instance.on_label(row)
    assert len(instance.supervised_signals) == 1
    assert instance.supervised_signals[0]["brier"] == pytest.approx(0.64)
    with pytest.raises(ValueError):
        instance.on_label({**row, "probability": 0.9})
    with pytest.raises(ValueError):
        instance.on_label({**row, "transaction_id": "missing"})


def test_dual_channel_independent_of_feature_change(monkeypatch):
    import pandas as pd

    now = pd.Timestamp("2020-01-02T00:00:00Z")
    instance = object.__new__(DualMonitor)
    instance.ref = _cohort(70)
    current = _cohort(200)
    instance.events = []
    instance.arrived = {}
    for i, item in enumerate(current):
        tid = str(i)
        instance.events.append({"transaction_id": tid, "event_time": now - pd.Timedelta(hours=4)})
        instance.arrived[tid] = {
            "transaction_id": tid,
            "label": item["label"],
            "probability": item["probability"],
            "label_time": now - pd.Timedelta(hours=2),
        }
    instance.config = {
        "maturity": {
            "horizon_hours": 3,
            "window": 2000,
            "minimum": 500,
            "positives": 20,
            "negatives": 100,
            "coverage": 0.9,
        },
        "quiet_to_resolve": 2,
    }

    def state():
        return {"streak": 0, "first": None, "active": None, "quiet": 0, "incidents": []}

    instance.states = {"family": state(), "dual": state()}
    instance.conditional_streak = 0
    instance.loss_alerts = []
    instance.conditional_alerts = []

    def base(self, timestamp):
        return {
            "maturity": {"reference_status": "adequate"},
            "candidates": {"family": False},
            "performance": {"degraded": False, "persistent_degradation": False},
            "assessments": {"family": {"assessment": "continue monitoring"}},
        }

    monkeypatch.setattr(ReliabilityMonitor, "on_snapshot", base)
    for i in range(3):
        result = instance.on_snapshot(now + pd.Timedelta(minutes=i))
    assert result["supervised"]["conditional"]["changed"]
    assert len(instance.states["dual"]["incidents"]) == 1
    assert instance.states["dual"]["incidents"][0]["label_dependent_trigger"]
    assert "suspected concept drift" not in result["supervised"]["tags"]
    assert result["supervised"]["adaptation_assessment"] == "continue monitoring"
