import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from darwin.data import CATEGORICAL, NUMERIC, generate
from darwin.phase3 import execute
from darwin.scenarios import Scenario, make_scenario, progress
from darwin.streaming import Replay, VirtualClock, calibration, cohort_metrics


class ConstantModel:
    def predict_proba(self, features):
        assert set(features.columns) == set(NUMERIC + CATEGORICAL)
        return np.tile([0.7, 0.3], (len(features), 1))


def prepared():
    df = generate(20, 0.2, 9, 0)
    tx = df[["transaction_id", "timestamp", *NUMERIC, *CATEGORICAL]].copy()
    labels = df[["transaction_id", "fraud", "label_available_at"]].copy()
    return tx, labels


def test_virtual_clock_and_equal_time_ordering():
    clock = VirtualClock()
    clock.advance("2020-01-01T00:00:00Z")
    with pytest.raises(ValueError):
        clock.advance("2019-12-31T00:00:00Z")
    tx, labels = prepared()
    tx.loc[1, "timestamp"] = tx.loc[0, "timestamp"]
    labels.loc[1, "label_available_at"] = tx.loc[0, "timestamp"]
    replay = Replay(
        ConstantModel(),
        "constant",
        0.5,
        tx.timestamp.min(),
        tx.timestamp.max(),
        interval_minutes=1,
        window_count=4,
        window_hours=1,
    ).run(tx, labels)
    at_start = [
        e["kind"] for e in replay.ledger if e["simulated_time"] == tx.timestamp.min().isoformat()
    ]
    assert at_start == [
        "experiment_start",
        "model_loaded",
        "transaction",
        "prediction",
        "transaction",
        "prediction",
        "label_arrival",
        "label_arrival",
        "snapshot",
    ]
    with pytest.raises(ValueError, match="single-use"):
        replay.run(tx, labels)


def test_delay_missing_censor_and_cohorts():
    tx, labels = prepared()
    labels.loc[0, "label_available_at"] = tx.timestamp.iloc[5]
    labels.loc[1, "label_available_at"] = tx.timestamp.iloc[3]
    labels.loc[2, "label_available_at"] = pd.NaT
    labels.loc[3, "label_available_at"] = tx.timestamp.max() + pd.Timedelta(hours=1)
    replay = Replay(
        ConstantModel(),
        "constant",
        0.5,
        tx.timestamp.min(),
        tx.timestamp.max(),
        interval_minutes=5,
        window_count=4,
        window_hours=0.1,
    ).run(tx, labels)
    assert len(replay.received) == 18 and len(replay.missing) == 1
    arrivals = [e["transaction_id"] for e in replay.ledger if e["kind"] == "label_arrival"]
    assert arrivals.index(tx.transaction_id.iloc[1]) < arrivals.index(tx.transaction_id.iloc[0])
    assert tx.transaction_id.iloc[3] not in replay.received
    final = replay.snapshots[-1]
    assert final["event_cohort"]["n"] == 4 and final["arrival_cohort"]["n"] == 4
    assert final["time_window"]["n"] == 6
    assert any(s["event_cohort"]["n"] != s["arrival_cohort"]["n"] for s in replay.snapshots)
    assert cohort_metrics([], 0.5)["status"] == "insufficient_evidence"
    assert calibration([])["brier"] is None


def test_invalid_duplicates_and_missing_labels():
    tx, labels = prepared()

    def replay():
        return Replay(ConstantModel(), "m", 0.5, tx.timestamp.min(), tx.timestamp.max())

    with pytest.raises(ValueError, match="duplicate transaction"):
        replay().run(pd.concat([tx, tx.iloc[:1]]), labels)
    with pytest.raises(ValueError, match="duplicate label"):
        replay().run(tx, pd.concat([labels, labels.iloc[:1]]))
    bad = labels.copy()
    bad.loc[0, "label_available_at"] = tx.timestamp.iloc[0] - pd.Timedelta(minutes=1)
    with pytest.raises(ValueError, match="precedes"):
        replay().run(tx, bad)


def test_scenarios_and_isolation():
    base = Scenario(evaluation_size=50, onset=20, duration=10, recurrence=10)
    stationary, truth = make_scenario(base)
    assert np.count_nonzero(progress(base)) == 0
    for pattern in ("sudden", "gradual", "incremental", "recurring"):
        cfg = Scenario(
            name=pattern,
            pattern=pattern,
            mechanism="concept",
            evaluation_size=50,
            onset=20,
            duration=10,
            recurrence=10,
        )
        data, oracle = make_scenario(cfg)
        assert np.all(progress(cfg)[:20] == 0)
        assert np.any(progress(cfg)[20:] > 0)
        assert_frame_equal(
            stationary.iloc[: base.train_size + base.validation_size],
            data.iloc[: base.train_size + base.validation_size],
        )
        assert "strength" in oracle and "strength" not in data.columns
        again, _ = make_scenario(cfg)
        assert_frame_equal(data, again)
    with pytest.raises(ValueError):
        Scenario(pattern="bad")
    with pytest.raises(ValueError):
        Scenario(intensity=float("nan"))


def test_future_truth_cannot_change_predictions():
    tx, labels = prepared()
    tx["hidden_schedule"] = "secret"
    tx2 = tx.copy()
    tx2["hidden_schedule"] = "changed"
    labels2 = labels.copy()
    labels2["fraud"] = 1 - labels2.fraud

    class FeatureModel:
        def predict_proba(self, frame):
            assert set(frame.columns) == set(NUMERIC + CATEGORICAL)
            p = np.asarray(frame["amount"]) / (100 + np.asarray(frame["amount"]))
            return np.column_stack((1 - p, p))

    a = Replay(FeatureModel(), "m", 0.5, tx.timestamp.min(), tx.timestamp.max()).run(tx, labels)
    b = Replay(FeatureModel(), "m", 0.5, tx.timestamp.min(), tx.timestamp.max()).run(tx2, labels2)
    assert [x["probability"] for x in a.observed] == [x["probability"] for x in b.observed]


def test_end_to_end(tmp_path):
    cfg = Scenario(
        train_size=5000,
        validation_size=1500,
        evaluation_size=20,
        onset=10,
        duration=10,
        monitoring_every=5,
        window_count=10,
        window_hours=1,
        seed=201,
    )
    path, summary = execute(cfg, tmp_path)
    assert summary["observed"] == 20
    assert (path / "ground_truth.json").exists() and (path / "ledger.jsonl").exists()
    assert (path / "predictions.csv").exists() and (path / "monitoring.json").exists()
    assert summary["model"]["threshold_selection"]["status"] == "selected"


def test_stochastic_delays_and_incremental_frequency():
    cfg = Scenario(
        name="test",
        pattern="incremental",
        mechanism="combined",
        affected_feature="frequency",
        evaluation_size=40,
        onset=20,
        duration=5,
        delay_mode="exponential",
        missing_fraction=0.25,
    )
    data, _ = make_scenario(cfg)
    evaluation = data.iloc[cfg.train_size + cfg.validation_size :]
    assert evaluation.label_available_at.isna().any()
    assert (
        evaluation.label_available_at.dropna()
        >= evaluation.loc[evaluation.label_available_at.notna(), "timestamp"]
    ).all()


def test_failure_is_recorded(tmp_path):
    config = Scenario(train_size=100, validation_size=100, evaluation_size=20, onset=10)
    with pytest.raises(ValueError, match="insufficient"):
        execute(config, tmp_path)
    paths = list(tmp_path.glob("*/failure.json"))
    assert len(paths) == 1
    assert "experiment_failure" in (paths[0].parent / "ledger.jsonl").read_text()


def test_missing_label_event_is_rejected():
    tx, labels = prepared()
    replay = Replay(ConstantModel(), "m", 0.5, tx.timestamp.min(), tx.timestamp.max())
    with pytest.raises(ValueError, match="explicit missing"):
        replay.run(tx, labels.iloc[:-1])
