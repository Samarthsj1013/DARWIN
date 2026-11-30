from pathlib import Path

import pandas as pd

from darwin.reliability import assess, evidence_families, mature_cohort
from darwin.strict_matching import strict_match
from scripts.phase45_audit import audit
from scripts.phase45_study import digest, fingerprint


def test_grouping_deduplicates_correlated_evidence():
    evidence = [
        {"state": "detection", "category": "feature", "signal": "amount", "detector": x}
        for x in ("ks", "psi", "wasserstein")
    ]
    families = evidence_families(evidence)
    assert (
        len(families) == 1
        and len(families["numerical"]) == 1
        and len(families["numerical"]["amount"]) == 3
    )
    result = assess(
        families, {"persistent_degradation": False}, {"status": "mature_enough"}, confirmed=True
    )
    assert (
        result["assessment"] == "continue monitoring"
        and "observed feature distribution change" in result["tags"]
    )


def test_maturity_and_missing_labels_do_not_imply_degradation():
    now = pd.Timestamp("2020-01-02T00:00:00Z")
    events = [
        {"event_time": now - pd.Timedelta(hours=4), "transaction_id": str(i)} for i in range(10)
    ]
    arrived = {
        str(i): {"label": i % 2, "probability": 0.2, "label_time": now - pd.Timedelta(hours=2)}
        for i in range(3)
    }
    status, cohort = mature_cohort(
        events, arrived, now, minimum=2, positives=1, negatives=1, coverage=0.9
    )
    assert status["status"] == "incomplete_or_insufficient" and len(cohort) == 3
    a = assess({}, {"degraded": False, "persistent_degradation": False}, status, confirmed=True)
    assert (
        a["assessment"] == "insufficient evidence"
        and "observed performance degradation" not in a["tags"]
    )
    b = assess({}, {"persistent_degradation": True}, {"status": "mature_enough"}, confirmed=False)
    assert b["assessment"] == "continue monitoring"
    c = assess(
        {"quality": {"amount": ["missing"]}},
        {"persistent_degradation": True},
        {"status": "mature_enough"},
        confirmed=True,
    )
    assert c["assessment"] == "data quality remediation required"


def test_strict_matching_preonset_late_and_recurring():
    r = strict_match(
        [100, 500],
        [
            {"first_index": 90, "confirmation_index": 110},
            {"first_index": 120, "confirmation_index": 140},
            {"first_index": 600, "confirmation_index": 800},
        ],
        1000,
        horizon=200,
        label_arrivals=[{"event": 101, "arrival": 160}],
    )
    assert (
        r["matched"] == 1 and r["missed"] == 1 and r["overlapping_preonset"] == 1 and r["late"] == 1
    )
    assert r["matches"][0]["first_evidence"] == 120 and r["matches"][0]["delay"] == 40


def test_fingerprint_mutation_and_config_hash(tmp_path):
    path = tmp_path / "file"
    path.write_text("a")
    before = fingerprint([path])
    path.write_text("b")
    assert fingerprint([path]) != before and digest({"a": 1, "b": 2}) == digest({"b": 2, "a": 1})


def test_forensic_audit_reconstructs_eight(tmp_path):
    root = Path("artifacts/outputs/phase4-suite-6a226642eb834b7c9cf699abc4a3b40c")
    if not root.exists():
        import pytest

        pytest.skip("historical local artifacts are optional")
    rows = audit(root, tmp_path / "audit")
    assert len(rows) == 8 and all(len(x["confirmation_history"]) >= 2 for x in rows)
    assert (tmp_path / "audit" / "false_incidents.json").exists()


def test_calibration_does_not_use_evaluation_labels():
    from darwin.calibration_study import calibration_experiment
    from darwin.data import generate

    data = generate(16000, 0.05, 623, 1, signal="moderate")
    changed = data.copy()
    changed.loc[changed.index[11000:], "fraud"] = 1 - changed.loc[changed.index[11000:], "fraud"]
    one = calibration_experiment(623, data)
    two = calibration_experiment(623, changed)
    assert all(
        one["metrics"][name]["threshold"] == two["metrics"][name]["threshold"]
        for name in one["metrics"]
    )


def test_monitor_reference_coverage_and_runtime_metadata_isolation(monkeypatch):
    from darwin import reliability

    class Original:
        def __init__(self, *args, **kwargs):
            pass

        def on_prediction(self, record):
            pass

        def on_label(self, record):
            pass

        def on_snapshot(self, now):
            return {"evidence": []}

    monkeypatch.setattr(reliability, "Monitor", Original)
    config = {
        "maturity": {
            "horizon_hours": 3,
            "window": 10,
            "minimum": 2,
            "positives": 1,
            "negatives": 1,
            "coverage": 0.9,
        },
        "auc_drop": 0.15,
        "performance_persistence": 2,
        "min_feature_effect": 0.15,
        "confirmations": {"single": 2, "family": 3, "persistent": 4},
        "quiet_to_resolve": 2,
    }
    now = pd.Timestamp("2020-01-02T00:00:00Z")
    reference = [{"label": 0, "probability": 0.1}, {"label": 1, "probability": 0.9}]

    def run(hidden, coverage):
        monitor = reliability.ReliabilityMonitor(
            [], [], [], reference, 0.5, config, reference_coverage=coverage
        )
        for i in range(2):
            monitor.on_prediction(
                {
                    "event_time": now - pd.Timedelta(hours=4),
                    "transaction_id": str(i),
                    "scenario_truth": hidden,
                }
            )
            monitor.on_label(
                {
                    "transaction_id": str(i),
                    "label": i,
                    "probability": 0.9 - 0.8 * i,
                    "label_time": now - pd.Timedelta(hours=2),
                }
            )
        return monitor.on_snapshot(now)

    assert run("concept", 1) == run("stationary", 1)
    partial = run("concept", 0.5)
    assert partial["maturity"]["reference_status"] == "insufficient"
    assert partial["performance"]["auc_drop"] is None
    assert partial["assessment"]["assessment"] == "insufficient evidence"


def test_missed_episode_retains_first_postchange_label():
    result = strict_match([100], [], 500, label_arrivals=[{"event": 105, "arrival": 180}])
    assert result["missed"] == 1
    assert result["matches"][0]["first_postchange_label"] == 180
    assert result["matches"][0]["delay"] is None


def test_future_labels_do_not_change_current_mature_cohort():
    now = pd.Timestamp("2020-01-02T00:00:00Z")
    events = [{"transaction_id": "known", "event_time": now - pd.Timedelta(hours=4)}]
    arrived = {"known": {"label": 1, "label_time": now - pd.Timedelta(hours=2)}}
    future = {
        **arrived,
        "not_yet_observed": {"label": 0, "label_time": now + pd.Timedelta(hours=1)},
    }
    options = {"minimum": 1, "positives": 1, "negatives": 0, "coverage": 1.0}
    assert mature_cohort(events, arrived, now, **options) == mature_cohort(
        events, future, now, **options
    )
