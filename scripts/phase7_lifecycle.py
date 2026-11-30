"""Repeatable, local lifecycle demonstration; creates a fresh output directory."""

import hashlib
import json
import platform
import sqlite3
import time
import uuid
from pathlib import Path

import joblib

from darwin.memory.reuse import load_candidate
from darwin.registry.store import Registry


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    sources = (
        Path("scripts/phase7_lifecycle.py"),
        Path("src/darwin/registry/store.py"),
        Path("src/darwin/registry/integration.py"),
        Path("src/darwin/memory/reuse.py"),
    )
    source_before = {str(path): digest(path) for path in sources}
    root = Path("artifacts/outputs") / ("phase7-" + uuid.uuid4().hex[:12])
    root.mkdir(parents=True, exist_ok=False)
    champion = Path("artifacts/outputs/7abf4222830c48d0afa8f148c07977cc/logistic.joblib")
    before = digest(champion)
    for name in ("a", "b", "c", "d", "e"):
        joblib.dump({"research_fixture": name}, root / (name + ".joblib"))
    r = Registry(root / "registry.sqlite", root)
    initial_registry_bytes = (root / "registry.sqlite").stat().st_size
    meta = {
        "family": "fixture",
        "feature_schema": {"x": "float"},
        "preprocessing": "fixture",
        "calibration": "none",
        "threshold": 0.5,
        "training_cutoff": "2020-01-01T00:00:00+00:00",
    }
    ev = {
        "independent": True,
        "passed": True,
        "n": 100,
        "positive": 10,
        "negative": 90,
        "data_quality": True,
        "metrics": {"ap": 0.8},
        "resources": {"seconds": 1},
        "validation_start": "2020-01-02T00:00:00+00:00",
        "validation_end": "2020-01-03T00:00:00+00:00",
        "comparison_ids_sha256": "fixture-cohort",
    }
    results = {}

    def register(name, metadata=meta, passed=True, parent=None):
        r.register(name, root / (name + ".joblib"), metadata, parent)
        r.validate(name, {**ev, "passed": passed})

    def approval(name, action="promote"):
        policy = {
            "expected_" + k: meta[k] for k in ("feature_schema", "preprocessing", "calibration")
        }
        request = r.request(action, name, "local operator", "lifecycle demonstration", policy)
        r.decide(request, "local operator", True)
        return request

    def execute(name, action="promote"):
        request = approval(name, action)
        r.execute(request, "local operator")
        return request

    def rejected(fn):
        try:
            fn()
        except (ValueError, sqlite3.IntegrityError):
            return True
        return False

    started = time.perf_counter()
    register("a")
    registration_seconds = time.perf_counter() - started
    results["A"] = r.model("a")["state"] == "validated"
    register("c", passed=False)
    results["B"] = not r.eligibility("c", {})["eligible"] and r.active() is None
    started = time.perf_counter()
    request = execute("a")
    promotion_seconds = time.perf_counter() - started
    results["C"] = r.active() == "a"
    register("b", parent="a")
    stale = approval("b")
    execute("b")
    results["L"] = rejected(lambda: r.execute(stale, "local operator")) and r.active() == "b"
    started = time.perf_counter()
    execute("a", "rollback")
    rollback_seconds = time.perf_counter() - started
    results["D"] = r.active() == "a"
    results["I"] = rejected(lambda: r.execute(request, "local operator"))
    results["H"] = rejected(lambda: r.request("promote", "b", "", "test", {}))
    register("d", parent="a")
    (root / "d.joblib").write_bytes(b"corrupted fixture")
    results["E"] = not r.eligibility("d", {})["eligible"]
    register("e", {**meta, "feature_schema": {"other": "float"}}, parent="a")
    results["G"] = not r.eligibility("e", {})["eligible"]
    failure_request = approval("b")
    r.db.execute(
        "CREATE TRIGGER fail_pointer BEFORE UPDATE ON pointer "
        "BEGIN SELECT RAISE(ABORT, 'injected'); END"
    )
    results["J"] = (
        rejected(lambda: r.execute(failure_request, "op"))
        and r.active() == "a"
        and r.model("a")["state"] == "active"
        and r.model("b")["state"] == "superseded"
    )
    r.db.execute("DROP TRIGGER fail_pointer")
    r.execute(failure_request, "op")
    (root / "a.joblib").write_bytes(b"corrupted rollback fixture")
    results["F"] = not r.eligibility("a", {})["eligible"] and r.active() == "b"
    # A verified registered artifact remains subject to the Phase 6 time gate.
    b = r.model("b")
    reuse = {
        "available_at": "2020-01-03T00:00:00Z",
        "family": "fixture",
        "feature_schema": meta["feature_schema"],
        "preprocessing": "fixture",
        "calibration": "none",
        "threshold": 0.5,
        "artifact_sha256": b["sha256"],
    }
    expected = {
        k: reuse[k]
        for k in ("family", "feature_schema", "preprocessing", "calibration", "threshold")
    }
    results["K"] = load_candidate(
        b["artifact"], reuse, expected, "2020-01-04T00:00:00Z", trust=True
    ) == {"research_fixture": "b"}
    count = r.db.execute("SELECT COUNT(*) FROM audit").fetchone()[0]
    r.close()
    r = Registry(root / "registry.sqlite", root)
    results["M"] = (
        r.active() == "b" and r.db.execute("SELECT COUNT(*) FROM audit").fetchone()[0] == count
    )
    results["N"] = digest(champion) == before
    timings = {"metadata_seconds": [], "checksum_seconds": []}
    for _ in range(20):
        start = time.perf_counter()
        r.model("b")
        timings["metadata_seconds"].append(time.perf_counter() - start)
        start = time.perf_counter()
        r.verify("b")
        timings["checksum_seconds"].append(time.perf_counter() - start)
    timings.update(registration_seconds=[], promotion_seconds=[], rollback_seconds=[])
    samples = root / "performance"
    samples.mkdir()
    for index in range(10):
        sample = samples / str(index)
        sample.mkdir()
        (sample / "a").write_bytes(b"sample-a")
        (sample / "b").write_bytes(b"sample-b")
        benchmark = Registry(sample / "registry.sqlite", sample)
        start = time.perf_counter()
        benchmark.register("a", sample / "a", meta)
        timings["registration_seconds"].append(time.perf_counter() - start)
        benchmark.validate("a", ev)
        benchmark.register("b", sample / "b", meta, "a")
        benchmark.validate("b", ev)
        for action, target, bucket in (
            ("promote", "a", None),
            ("promote", "b", "promotion_seconds"),
            ("rollback", "a", "rollback_seconds"),
        ):
            policy = {
                "expected_" + k: meta[k] for k in ("feature_schema", "preprocessing", "calibration")
            }
            req = benchmark.request(action, target, "operator", "measurement", policy)
            benchmark.decide(req, "operator", True)
            start = time.perf_counter()
            benchmark.execute(req, "operator")
            if bucket:
                timings[bucket].append(time.perf_counter() - start)
        benchmark.close()
    report = {
        "scenarios": results,
        "timings": timings,
        "source_before_sha256": source_before,
        "source_after_sha256": {str(path): digest(path) for path in sources},
        "registration_and_validation_seconds": registration_seconds,
        "promotion_workflow_seconds": promotion_seconds,
        "rollback_workflow_seconds": rollback_seconds,
        "registry_bytes": (root / "registry.sqlite").stat().st_size,
        "initial_registry_bytes": initial_registry_bytes,
        "registry_growth_bytes": (root / "registry.sqlite").stat().st_size - initial_registry_bytes,
        "audit_events": count,
        "audit_payload_bytes": r.db.execute(
            "SELECT COALESCE(SUM(length(detail)+length(event)+length(at)),0) FROM audit"
        ).fetchone()[0],
        "champion_path": str(champion),
        "champion_before_sha256": before,
        "champion_after_sha256": digest(champion),
        "python": platform.python_version(),
        "platform": platform.platform(),
        "limitations": "Fixture artifacts and asserted validation; K checks the Phase 6 loader, "
        "not the full memory wrapper. Not production security or recovery evidence.",
    }
    r.close()
    with (root / "manifest.json").open("x", encoding="utf-8") as out:
        json.dump(report, out, indent=2)
    print(root)
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
