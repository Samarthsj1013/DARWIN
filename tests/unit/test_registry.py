"""Registry safety and transaction boundaries."""

import sqlite3
import subprocess
import sys

import pytest

from darwin.registry.integration import register_candidate
from darwin.registry.store import Registry


@pytest.fixture
def setup(tmp_path):
    root = tmp_path / "artifacts"
    root.mkdir()
    for name in ("one", "two", "bad"):
        (root / name).write_bytes(name.encode())
    registry = Registry(tmp_path / "registry.db", root)
    yield registry, root, tmp_path
    registry.close()


def meta(schema="v1"):
    return {
        "family": "logistic",
        "feature_schema": schema,
        "preprocessing": {},
        "calibration": "none",
        "threshold": 0.5,
        "training_cutoff": "2020-01-01T00:00:00+00:00",
    }


def evidence(passed=True):
    return {
        "independent": True,
        "passed": passed,
        "n": 100,
        "positive": 10,
        "negative": 90,
        "data_quality": True,
        "metrics": {"ap": 0.8},
        "resources": {"seconds": 1},
        "validation_start": "2020-01-02T00:00:00+00:00",
        "validation_end": "2020-01-03T00:00:00+00:00",
        "comparison_ids_sha256": "independent-test-cohort",
    }


def activate(registry, model, action="promote"):
    metadata = registry.model(model)["metadata"]
    policy = {
        "min_metrics": {"ap": 0.5},
        **{
            "expected_" + k: metadata[k] for k in ("feature_schema", "preprocessing", "calibration")
        },
    }
    request = registry.request(action, model, "researcher", "test", policy)
    registry.decide(request, "researcher", True)
    registry.execute(request, "researcher")
    return request


def test_lifecycle_and_restart(setup):
    r, root, tmp = setup
    r.register("a", root / "one", meta())
    r.validate("a", evidence())
    activate(r, "a")
    r.register("b", root / "two", meta(), parent="a")
    r.validate("b", evidence())
    req = activate(r, "b")
    with pytest.raises(ValueError):
        r.execute(req, "researcher")
    activate(r, "a", "rollback")
    assert r.active() == "a"
    other = Registry(tmp / "registry.db", root)
    assert other.active() == "a"
    assert other.model("b")["parent"] == "a"
    assert other.db.execute("SELECT COUNT(*) FROM audit").fetchone()[0] >= 10
    other.close()


def test_corruption_stale_and_incompatible(setup):
    r, root, _ = setup
    r.register("a", root / "one", meta())
    r.validate("a", evidence())
    activate(r, "a")
    r.register("b", root / "two", meta(), parent="a")
    r.validate("b", evidence())
    stale = r.request("promote", "b", "op", "reason", {})
    r.decide(stale, "op", True)
    activate(r, "b")
    with pytest.raises(ValueError, match="stale"):
        r.execute(stale, "op")
    (root / "one").write_bytes(b"corrupt")
    assert not r.eligibility("a", {})["eligible"]
    failed = r.request("rollback", "a", "op", "reason", {})
    with pytest.raises(ValueError):
        r.decide(failed, "op", True)
    r.register("c", root / "bad", meta("different"), parent="b")
    r.validate("c", evidence())
    assert "incompatible feature_schema" in r.eligibility("c", {})["reasons"]
    assert r.active() == "b"


def test_rejections_and_immutability(setup):
    r, root, _ = setup
    r.register("a", root / "one", meta())
    with pytest.raises(sqlite3.IntegrityError):
        r.register("a", root / "one", meta())
    with pytest.raises(sqlite3.IntegrityError):
        r.register("orphan", root / "two", meta(), parent="missing")
    with pytest.raises(ValueError):
        r.request("promote", "a", "", "reason", {})
    r.validate("a", evidence(False))
    assert not r.eligibility("a", {})["eligible"]
    with pytest.raises(sqlite3.IntegrityError):
        r.db.execute("UPDATE models SET artifact='other' WHERE id='a'")
    with pytest.raises(sqlite3.IntegrityError):
        r.db.execute("DELETE FROM audit")


def test_transaction_failure_and_revalidation(setup):
    r, root, _ = setup
    r.register("a", root / "one", meta())
    r.validate("a", evidence())
    activate(r, "a")
    r.register("b", root / "two", meta(), parent="a")
    r.validate("b", evidence())
    request = r.request("promote", "b", "op", "reason", {})
    r.decide(request, "op", True)
    r.db.execute(
        "CREATE TRIGGER fail_pointer BEFORE UPDATE ON pointer "
        "BEGIN SELECT RAISE(ABORT, 'injected failure'); END"
    )
    with pytest.raises(sqlite3.IntegrityError):
        r.execute(request, "op")
    assert r.active() == "a"
    assert r.model("a")["state"] == "active"
    assert r.model("b")["state"] == "validated"
    r.db.execute("DROP TRIGGER fail_pointer")
    (root / "two").write_bytes(b"corrupted")
    with pytest.raises(ValueError, match="ineligible"):
        r.execute(request, "op")
    assert r.active() == "a"


def test_temporal_validation_and_quarantine(setup):
    r, root, _ = setup
    r.register("a", root / "one", meta())
    data = evidence()
    data["validation_start"] = "2019-01-01T00:00:00+00:00"
    with pytest.raises(ValueError):
        r.validate("a", data)
    r.transition("a", "quarantined", "op", "suspicious artifact")
    with pytest.raises(ValueError):
        r.validate("a", evidence())
    assert not r.eligibility("a", {})["eligible"]


def test_import_candidate_checks_cohort_and_chronology(setup):
    r, root, _ = setup
    import hashlib

    candidate = {
        "candidate_id": "candidate",
        "artifact_path": str(root / "one"),
        "artifact_sha256": hashlib.sha256((root / "one").read_bytes()).hexdigest(),
        "family": "logistic",
        "feature_schema": "v1",
        "preprocessing": {},
        "threshold": 0.5,
        "strategy": "full_history",
        "comparison_ids_sha256": "cohort",
        "status": "recommended for future review",
        "metrics": {"ap": 0.8},
        "training_seconds": 1,
    }
    report = {
        "status": "completed",
        "request": {
            "request_id": "req",
            "threshold_cutoff": "2020-01-01T00:00:00Z",
            "comparison_cutoff": "2020-01-02T00:00:00Z",
        },
        "comparison_ids_sha256": "other",
        "candidates": [candidate],
        "partitions": {
            "comparison": {
                "eligible": 100,
                "positive": 10,
                "negative": 90,
                "maturity_status": "adequate",
            }
        },
    }
    with pytest.raises(ValueError, match="cohort"):
        register_candidate(r, report, "candidate")
    report["comparison_ids_sha256"] = "cohort"
    register_candidate(r, report, "candidate", experience_id="exp")
    assert r.model("candidate")["metadata"]["historical_experience_id"] == "exp"
    assert not r.eligibility("candidate", {})["eligible"]
    assert r.active() is None


def test_refuses_unrelated_database(tmp_path):
    database = tmp_path / "memory.sqlite"
    db = sqlite3.connect(database)
    db.execute("CREATE TABLE experiences (id TEXT PRIMARY KEY)")
    db.close()
    with pytest.raises(ValueError, match="isolated"):
        Registry(database, tmp_path)
    db = sqlite3.connect(database)
    assert db.execute("SELECT name FROM sqlite_master WHERE type='table'").fetchall() == [
        ("experiences",)
    ]
    db.close()


def test_cli_lists_and_refuses_overwrite(setup):
    r, root, tmp = setup
    r.register("a", root / "one", meta())
    r.validate("a", evidence())
    activate(r, "a")
    command = [
        sys.executable,
        "-m",
        "darwin.registry.cli",
        "--database",
        str(tmp / "registry.db"),
        "--artifact-root",
        str(root),
    ]
    listing = subprocess.run([*command, "list"], check=True, capture_output=True, text=True)
    assert '"id": "a"' in listing.stdout
    active = subprocess.run([*command, "active"], check=True, capture_output=True, text=True)
    assert '"active": "a"' in active.stdout
    output = tmp / "export.json"
    subprocess.run([*command, "export", str(output)], check=True, capture_output=True, text=True)
    before = output.read_bytes()
    duplicate = subprocess.run([*command, "export", str(output)], capture_output=True, text=True)
    assert duplicate.returncode != 0
    assert output.read_bytes() == before


def test_approval_stays_stale_after_pointer_returns_to_same_model(setup):
    r, root, _ = setup
    r.register("a", root / "one", meta())
    r.validate("a", evidence())
    activate(r, "a")
    r.register("b", root / "two", meta(), "a")
    r.validate("b", evidence())
    old = r.request("promote", "b", "op", "reason", {})
    r.decide(old, "op", True)
    activate(r, "b")
    activate(r, "a", "rollback")
    with pytest.raises(ValueError, match="stale"):
        r.execute(old, "op")
    assert r.active() == "a"


def test_registration_rollback_and_conflicting_connections(setup):
    r, root, tmp = setup
    r.db.execute(
        "CREATE TRIGGER fail_registration BEFORE INSERT ON states "
        "BEGIN SELECT RAISE(ABORT, 'injected'); END"
    )
    with pytest.raises(sqlite3.IntegrityError):
        r.register("a", root / "one", meta())
    assert r.db.execute("SELECT COUNT(*) FROM models").fetchone()[0] == 0
    r.db.execute("DROP TRIGGER fail_registration")
    r.register("a", root / "one", meta())
    r.validate("a", evidence())
    activate(r, "a")
    r.register("b", root / "two", meta(), "a")
    r.validate("b", evidence())
    other = Registry(tmp / "registry.db", root)
    first = r.request("promote", "b", "op", "reason", {})
    second = other.request("promote", "b", "op", "reason", {})
    r.decide(first, "op", True)
    other.decide(second, "op", True)
    r.execute(first, "op")
    with pytest.raises(ValueError, match="stale"):
        other.execute(second, "op")
    assert other.active() == "b"
    other.close()
