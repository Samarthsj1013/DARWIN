import numpy as np
import pytest

from darwin.detectors import Categorical, Numerical, Sequential, holm
from darwin.diagnosis import Incidents, Reference, diagnose
from darwin.drift_benchmark import episodes, match_episodes


def test_numerical_constant_missing_and_effect():
    d = Numerical("x", minimum=20).fit(np.zeros(100))
    normal = d.evaluate(np.zeros(100))
    assert all(x.state == "normal" for x in normal)
    shifted = d.evaluate(np.ones(100))
    assert all(x.state == "detection" for x in shifted)
    short = d.evaluate([np.nan, 1])
    assert all(x.state == "insufficient" for x in short)
    d.reset()
    with pytest.raises(ValueError):
        d.evaluate([1])


def test_categorical_rare_and_unknown():
    d = Categorical("x", minimum=20).fit(["a"] * 95 + ["b"] * 5)
    rows = d.evaluate(["a"] * 90 + ["new"] * 10)
    assert "new" in rows[0].limitation
    assert rows[1].state == "insufficient"  # expected counts below 5
    assert (
        Categorical("x", minimum=2).fit(["a"] * 10).evaluate(["a"] * 10)[1].state == "insufficient"
    )


def test_holm_and_sequential():
    assert np.allclose(holm([0.01, 0.04, 0.03]), [0.03, 0.06, 0.06])
    with pytest.raises(ValueError):
        holm([1.1])
    for name in ("adwin", "page_hinkley", "ddm"):
        d = Sequential(name, "error", category="performance")
        for _ in range(100):
            d.update(0)
        for _ in range(100):
            result = d.update(1)
        assert result.current_n == 200
        d.reset()
        assert d.n == 0
    with pytest.raises(ValueError):
        Sequential("ddm", "error").update(0.5)


def test_reference_and_diagnosis_incident():
    r = Reference([1, 2], policy="fixed")
    r.advance([3])
    assert r.values == [1, 2]
    r.reset([4])
    assert r.values == [4] and r.revision == 2
    rolling = Reference([1, 2], policy="rolling", maxlen=2)
    rolling.advance([3])
    assert rolling.values == [2, 3]
    feature = {"state": "detection", "category": "feature", "detector": "ks", "signal": "amount"}
    insufficient = {
        "state": "insufficient",
        "category": "performance",
        "detector": "cohort_metrics",
        "signal": "labels",
    }
    assert diagnose([feature, insufficient])["classification"] == "suspected covariate shift"
    assert diagnose([insufficient])["classification"] == "insufficient evidence"
    seq = {"state": "detection", "category": "performance", "detector": "ddm", "signal": "error"}
    assert diagnose([seq, insufficient])["classification"] == "insufficient evidence"
    manager = Incidents(confirmation=2, cooldown=2)
    assert manager.update([feature], "t1") is None
    assert manager.update([feature], "t2")["confirmed_at"] == "t2"
    manager.update([], "t3")
    manager.update([], "t4")
    assert manager.active is None and len(manager.history) == 1


def test_benchmark_matches_once_and_counts_misses():
    r = match_episodes([100, 500], [120, 130, 900], end=999, horizon=200)
    assert (
        r["detected"] == 1 and r["missed"] == 1 and r["duplicates"] == 1 and r["false_alarms"] == 1
    )
    assert episodes({"strength": [0, 0, 1, 1, 0, 1]}) == [2, 5]


def test_temporal_mutation_no_future_detector_access():
    from darwin.data import CATEGORICAL, NUMERIC, generate
    from darwin.diagnosis import Monitor
    from darwin.streaming import Replay

    class M:
        def predict_proba(self, frame):
            return np.tile([0.7, 0.3], (len(frame), 1))

    data = generate(500, 0.2, 77, 0)
    features = data[NUMERIC + CATEGORICAL].iloc[:150].to_dict("records")

    def run(changed):
        tx = data.iloc[150:][["transaction_id", "timestamp", *NUMERIC, *CATEGORICAL]].copy()
        labels = data.iloc[150:][["transaction_id", "fraud", "label_available_at"]].copy()
        if changed:
            labels.loc[labels.index[-50:], "fraud"] = 1 - labels.loc[labels.index[-50:], "fraud"]
            tx["hidden_schedule"] = "not visible"
        m = Monitor(features, [0.3] * 150, data.fraud.iloc[:150], 0.5, window=100)
        Replay(
            M(),
            "constant",
            0.5,
            tx.timestamp.min(),
            tx.timestamp.max(),
            interval_minutes=50,
            observer=m,
        ).run(tx, labels)
        return m

    a = run(False)
    b = run(True)

    def earlier(m):
        return [r for r in m.observations if r["timestamp"] < data.timestamp.iloc[-50].isoformat()]

    assert earlier(a) == earlier(b)
    assert a.decisions[2]["diagnosis"] == b.decisions[2]["diagnosis"]


def test_end_to_end_detector_runner_and_lineage(tmp_path):
    import json

    from darwin.phase4 import execute
    from darwin.scenarios import Scenario

    config = Scenario(
        name="smoke",
        train_size=5000,
        validation_size=1500,
        evaluation_size=120,
        onset=60,
        duration=30,
        monitoring_every=30,
        window_count=100,
        window_hours=2,
    )
    path, result = execute(config, tmp_path)
    assert result["observed"] == 120
    assert (path / "ground_truth_evaluation_only.json").exists()
    assert (path / "observations.json").exists()
    assert (path / "benchmark.csv").exists() and (path / "monitoring.csv").exists()
    assert result["model"]["serialized_artifact_sha256"]
    assert "training_dataset_sha256" in result["model"]
    assert "source_sha256_at_run_start" in result["model"]
    assert (
        json.loads((path / "config.json").read_text())["detectors"]["reference"]
        == "fixed eligible validation"
    )


def test_explicit_reference_reset_and_rolling():
    from darwin.data import CATEGORICAL, NUMERIC, generate
    from darwin.diagnosis import Monitor

    data = generate(250, 0.2, 88, 0)
    features = data[NUMERIC + CATEGORICAL].to_dict("records")
    monitor = Monitor(
        features[:120], [0.2] * 120, data.fraud.iloc[:120], 0.5, reference_policy="rolling"
    )
    monitor.reset_reference(features[120:240], [0.3] * 120, data.fraud.iloc[120:240], advance=True)
    assert monitor.reference_lineage["revision"] == 2
    monitor.reset_reference(features[:120], [0.4] * 120, data.fraud.iloc[:120])
    assert monitor.reference_lineage["revision"] == 3
