"""Temporal isolation and guarded reuse for research memory."""

import sqlite3
from dataclasses import replace

import joblib
import pytest

from darwin.adaptation.contracts import Request
from darwin.data import generate
from darwin.memory.fingerprint import distance, fingerprint
from darwin.memory.retrieval import RetrievalPolicy, rank, retrieve
from darwin.memory.reuse import load_candidate
from darwin.memory.store import MemoryStore


def request():
    return Request(
        champion_id="c",
        operator="researcher",
        authorization_reason="study",
        trigger_source="operator",
        historical_end="2020-01-01T01:00:00Z",
        fit_cutoff="2020-01-01T02:00:00Z",
        requested_at="2020-01-01T02:00:00Z",
        calibration_cutoff="2020-01-01T03:00:00Z",
        threshold_cutoff="2020-01-01T04:00:00Z",
        comparison_cutoff="2020-01-01T05:00:00Z",
        permitted_strategies=("none", "recent_logistic", "full_logistic"),
        mode="offline_research",
    )


def request_at(when):
    from pandas import Timedelta, Timestamp

    t = Timestamp(when)
    return replace(
        request(),
        historical_end=(t - Timedelta(hours=1)).isoformat(),
        fit_cutoff=t.isoformat(),
        requested_at=t.isoformat(),
        calibration_cutoff=(t + Timedelta(hours=1)).isoformat(),
        threshold_cutoff=(t + Timedelta(hours=2)).isoformat(),
        comparison_cutoff=(t + Timedelta(hours=3)).isoformat(),
    )


@pytest.fixture
def example():
    data = generate(1000, seed=32, delay_hours=1)
    return data, fingerprint(data, "2020-01-01T08:00:00Z", "logistic")


def test_hidden_and_future_information_isolation(example):
    data, original = example
    data["hidden_regime"] = "future"
    data.loc[data.timestamp > "2020-01-01T08:00:00Z", "fraud"] = 1
    data.loc[data.label_available_at > "2020-01-01T08:00:00Z", "fraud"] = 1
    assert fingerprint(data, original.cutoff, "logistic") == original


def test_missing_and_incompatible_evidence(example):
    _, fp = example
    scales = dict.fromkeys(fp.values, 1.0)
    assert distance(fp, fp, scales)[0] == 0
    assert distance(fp, replace(fp, family="forest"), scales)[2]
    assert distance(fp, replace(fp, values=dict.fromkeys(fp.values)), scales)[2]


def test_as_of_is_append_only_and_stream_isolated(example, tmp_path):
    _, fp = example
    store = MemoryStore(tmp_path / "memory.sqlite")
    store.add_experience(
        "one",
        "stream-a",
        "2020-01-02T00:00Z",
        "2020-01-02T00:00Z",
        "2020-01-01T08:00Z",
        fp.record(),
        {"strategy": "recent_logistic"},
    )
    store.add_outcome(
        "comparison",
        "one",
        "comparison",
        "2020-01-03T00:00Z",
        "2020-01-03T00:00Z",
        {"n": 500, "positive": 20, "negative": 480, "improvement": -0.02},
    )
    before = store.as_of("stream-a", "2020-01-02T12:00Z")
    assert before[0]["outcomes"] == []
    store.add_outcome(
        "later",
        "one",
        "retrospective",
        "2020-01-05T00:00Z",
        "2020-01-05T00:00Z",
        {"improvement": 1.0},
    )
    assert store.as_of("stream-a", "2020-01-02T12:00Z") == before
    assert store.as_of("stream-b", "2020-01-06T00:00Z") == []
    with pytest.raises(sqlite3.IntegrityError):
        store.db.execute("UPDATE outcomes SET payload='{}'")
    with pytest.raises(sqlite3.IntegrityError):
        store.add_outcome(
            "comparison", "one", "comparison", "2020-01-03T00:00Z", "2020-01-03T00:00Z", {}
        )
    store.close()


def test_retrieval_negative_and_fallback(example, tmp_path):
    _, fp = example
    store = MemoryStore(tmp_path / "memory.sqlite")
    store.add_experience(
        "one",
        "a",
        "2020-01-02T00:00Z",
        "2020-01-02T00:00Z",
        fp.cutoff,
        fp.record(),
        {"strategy": "recent_logistic"},
    )
    store.add_outcome(
        "o",
        "one",
        "comparison",
        "2020-01-03T00:00Z",
        "2020-01-03T00:00Z",
        {"n": 500, "positive": 20, "negative": 480, "improvement": -0.02},
    )
    policy = RetrievalPolicy(scales=dict.fromkeys(fp.values, 1.0))
    result = retrieve(store, "a", "2020-01-04T00:00Z", fp, policy)
    assert result["accepted"][0]["outcome"]["improvement"] < 0
    baseline = ["full_logistic", "recent_logistic"]
    assert rank(request(), {"accepted": []}, baseline, 1, policy)["order"] == ["full_logistic"]
    assert (
        rank(replace(request(), mode="observation_only"), result, baseline, 1, policy)["order"]
        == []
    )
    with pytest.raises(ValueError, match="follows request"):
        rank(request(), result, baseline, 1, policy)
    assert rank(request_at("2020-01-04T00:00Z"), result, baseline, 1, policy)[
        "requires_independent_validation"
    ]
    store.close()


def test_artifact_checks_before_trusted_load(tmp_path):
    import hashlib

    path = tmp_path / "model.joblib"
    joblib.dump({"model": "example"}, path)
    meta = {
        "available_at": "2020-01-01T00:00Z",
        "family": "logistic",
        "feature_schema": ["x"],
        "preprocessing": "v1",
        "calibration": "none",
        "threshold": 0.5,
        "artifact_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
    expected = {
        key: meta[key]
        for key in ("family", "feature_schema", "preprocessing", "calibration", "threshold")
    }
    with pytest.raises(ValueError):
        load_candidate(path, meta, expected, "2020-01-02T00:00Z")
    assert (
        load_candidate(path, meta, expected, "2020-01-02T00:00Z", trust=True)["model"] == "example"
    )
    path.write_bytes(b"corrupt")
    with pytest.raises(ValueError, match="checksum"):
        load_candidate(path, meta, expected, "2020-01-02T00:00Z", trust=True)


def test_paired_validation_shared_predictions_and_insufficient_blocks():
    import numpy as np

    from darwin.memory.validation import validate_candidates

    y = np.tile([0, 0, 0, 1], 50)
    champion = np.full(len(y), 0.5)
    same = {"same": {"scores": champion, "threshold": 0.5}}
    result = validate_candidates(y, champion, same, block_size=20, draws=100)
    assert result["same"]["status"] == "rejected"
    assert result["same"]["adjusted_lower_bound"] == 0
    assert (
        validate_candidates(y, champion, same, block_size=100, draws=100)["same"]["status"]
        == "insufficient evidence"
    )


def test_authorized_wrapper_requires_validation_and_preserves_champion(tmp_path):
    from darwin.adaptation.engine import model_hash, train_model
    from darwin.memory.research import run_memory_research

    data = generate(9000, 0.05, 42, 1)

    def t(i):
        return data.timestamp.iloc[i].isoformat()

    r = replace(
        request(),
        historical_end=t(1999),
        fit_cutoff=t(3999),
        requested_at=t(3999),
        calibration_cutoff=t(4999),
        threshold_cutoff=t(5999),
        comparison_cutoff=t(7999),
        min_total=200,
        min_positive=5,
        min_negative=30,
        permitted_strategies=("none", "recent_logistic"),
    )
    champion = train_model("logistic", data.iloc[:1900], 42)
    before = model_hash(champion)
    store = MemoryStore(tmp_path / "memory.sqlite")
    current = fingerprint(data, r.requested_at, "logistic")
    policy = RetrievalPolicy(scales=dict.fromkeys(current.values, 1.0))
    root, report, decision = run_memory_research(
        r,
        data,
        champion,
        "logistic",
        0.5,
        r.comparison_cutoff,
        tmp_path / "runs",
        store,
        "stream",
        policy,
        1,
    )
    assert report["status"] == "completed"
    assert report["champion_unchanged"] and model_hash(champion) == before
    assert decision["status"] == "memory-free fallback"
    assert decision["ranking"]["requires_independent_validation"]
    assert (root / "memory_decision.json").exists()
    assert not store.as_of("stream", r.comparison_cutoff)
    assert store.as_of("stream", data.timestamp.iloc[8000].isoformat())
    store.close()


def test_cutoff_is_strict_at_subsecond_precision(example, tmp_path):
    _, fp = example
    store = MemoryStore(tmp_path / "memory.sqlite")
    store.add_experience(
        "one",
        "a",
        "2020-01-02T00:00:00Z",
        "2020-01-02T00:00:00Z",
        fp.cutoff,
        fp.record(),
        {"strategy": "recent_logistic"},
    )
    store.add_outcome(
        "o",
        "one",
        "comparison",
        "2020-01-03T00:00:00.000000001Z",
        "2020-01-03T00:00:00.000000001Z",
        {"n": 500, "positive": 20, "negative": 480, "improvement": 0.1},
    )
    assert store.as_of("a", "2020-01-03T00:00:00Z")[0]["outcomes"] == []
    assert store.as_of("a", "2020-01-03T00:00:00.000000001Z")[0]["outcomes"] == []
    assert len(store.as_of("a", "2020-01-03T00:00:00.000000002Z")[0]["outcomes"]) == 1
    store.close()


def test_conflicting_memory_uses_baseline_order(example, tmp_path):
    _, fp = example
    store = MemoryStore(tmp_path / "memory.sqlite")
    for idx, improvement in enumerate((0.05, -0.1)):
        ident = str(idx)
        store.add_experience(
            ident,
            "a",
            "2020-01-02T00:00Z",
            "2020-01-02T00:00Z",
            fp.cutoff,
            fp.record(),
            {"strategy": "recent_logistic"},
        )
        store.add_outcome(
            "o" + ident,
            ident,
            "comparison",
            "2020-01-03T00:00Z",
            "2020-01-03T00:00Z",
            {"n": 500, "positive": 20, "negative": 480, "improvement": improvement},
        )
    policy = RetrievalPolicy(scales=dict.fromkeys(fp.values, 1.0))
    result = retrieve(store, "a", "2020-01-04T00:00Z", fp, policy)
    ranked = rank(
        request_at("2020-01-04T00:00Z"), result, ["full_logistic", "recent_logistic"], 1, policy
    )
    assert ranked["reason"] == "conflicting outcomes"
    assert ranked["order"] == ["full_logistic"]
    with pytest.raises(ValueError, match="cutoff"):
        retrieve(store, "a", "2019-12-31T00:00Z", fp, policy)
    store.close()


def test_historical_reuse_is_independently_evaluated(tmp_path):
    from darwin.adaptation.engine import model_hash, train_model
    from darwin.memory.research import run_memory_research
    from darwin.registry.integration import register_candidate
    from darwin.registry.store import Registry

    data = generate(15000, 0.06, 401, 1)

    def t(i):
        return data.timestamp.iloc[i].isoformat()

    first = replace(
        request(),
        historical_end=t(1999),
        fit_cutoff=t(3999),
        requested_at=t(3999),
        calibration_cutoff=t(4999),
        threshold_cutoff=t(5999),
        comparison_cutoff=t(7999),
        min_total=200,
        min_positive=5,
        min_negative=30,
        permitted_strategies=("none", "recent_logistic"),
    )
    second = replace(
        first,
        permitted_strategies=("none", "recent_logistic", "historical_reuse"),
        request_id="second",
        historical_end=t(7999),
        fit_cutoff=t(9999),
        requested_at=t(9999),
        calibration_cutoff=t(10999),
        threshold_cutoff=t(11999),
        comparison_cutoff=t(13999),
    )
    champion = train_model("logistic", data.iloc[:1900], 401)
    before = model_hash(champion)
    store = MemoryStore(tmp_path / "memory.sqlite")
    fp = fingerprint(data, first.requested_at, "logistic")
    policy = RetrievalPolicy(scales=dict.fromkeys(fp.values, 10000.0))
    _, initial, _ = run_memory_research(
        first,
        data,
        champion,
        "logistic",
        0.5,
        first.comparison_cutoff,
        tmp_path / "first",
        store,
        "a",
        policy,
        1,
    )
    assert initial["status"] == "completed"
    history = next(
        x for x in store.as_of("a", second.requested_at) if x["metadata"].get("reuse_metadata")
    )
    registry = Registry(tmp_path / "registry.sqlite", tmp_path)
    register_candidate(
        registry, initial, history["metadata"]["candidate_id"], experience_id=history["id"]
    )
    _, current, decision = run_memory_research(
        second,
        data,
        champion,
        "logistic",
        0.5,
        second.comparison_cutoff,
        tmp_path / "second",
        store,
        "a",
        policy,
        1,
        enable_reuse=True,
        trust_artifacts=True,
        registry=registry,
    )
    assert decision["historical_reuse_attempts"][0]["status"] == "loaded"
    reused = [c for c in current["candidates"] if c["strategy"] == "historical_reuse"]
    assert len(reused) == 1 and "metrics" in reused[0]
    assert reused[0]["comparison_ids_sha256"] == current["comparison_ids_sha256"]
    assert reused[0]["candidate_id"] in decision["validation"]
    assert current["champion_unchanged"] and model_hash(champion) == before
    history = next(
        x for x in store.as_of("a", second.requested_at) if x["metadata"].get("reuse_metadata")
    )
    corrupt = tmp_path / "corrupt-fixture.joblib"
    corrupt.write_bytes(b"deliberately corrupted test fixture")
    metadata = dict(history["metadata"])
    metadata["candidate_artifact"] = str(corrupt)
    bad_store = MemoryStore(tmp_path / "bad.sqlite")
    bad_store.add_experience(
        "bad",
        "a",
        first.requested_at,
        first.comparison_cutoff,
        first.requested_at,
        history["fingerprint"],
        metadata,
    )
    comparison = next(x for x in history["outcomes"] if x["kind"] == "comparison")
    bad_store.add_outcome(
        "bad-outcome",
        "bad",
        "comparison",
        first.comparison_cutoff,
        first.comparison_cutoff,
        comparison["payload"],
    )
    _, bad_report, bad_decision = run_memory_research(
        second,
        data,
        champion,
        "logistic",
        0.5,
        second.comparison_cutoff,
        tmp_path / "bad-run",
        bad_store,
        "a",
        policy,
        1,
        enable_reuse=True,
        trust_artifacts=True,
    )
    assert bad_decision["historical_reuse_attempts"][0]["status"] == "rejected"
    assert "checksum" in bad_decision["historical_reuse_attempts"][0]["reason"]
    assert all(c["strategy"] != "historical_reuse" for c in bad_report["candidates"])
    assert model_hash(champion) == before
    bad_store.close()
    registry.close()
    store.close()


def test_direct_engine_reuse_requires_explicit_request_authorization(tmp_path):
    from darwin.adaptation.engine import run_research

    r = request()
    root, report = run_research(
        r,
        None,
        None,
        "logistic",
        0.5,
        r.comparison_cutoff,
        tmp_path,
        historical_candidates=[{"strategy": "historical_reuse", "model": object()}],
    )
    assert report["status"] == "authorisation required"
    assert "historical reuse" in report["reason"]
    assert (root / "audit.jsonl").exists()


def test_retrospective_updates_only_affect_later_decisions(example, tmp_path):
    _, fp = example
    store = MemoryStore(tmp_path / "memory.sqlite")
    store.add_experience(
        "a",
        "stream",
        "2020-01-02T00:00Z",
        "2020-01-02T00:00Z",
        fp.cutoff,
        fp.record(),
        {"strategy": "recent_logistic"},
    )
    store.add_outcome(
        "comparison",
        "a",
        "comparison",
        "2020-01-03T00:00Z",
        "2020-01-03T00:00Z",
        {"n": 500, "positive": 20, "negative": 480, "improvement": 0.1},
    )
    policy = RetrievalPolicy(scales=dict.fromkeys(fp.values, 1.0))

    def decision(when):
        retrieved = retrieve(store, "stream", when, fp, policy)
        return rank(request_at(when), retrieved, ["full_logistic", "recent_logistic"], 2, policy)

    before = decision("2020-01-04T00:00Z")
    store.add_outcome(
        "later",
        "a",
        "retrospective",
        "2020-01-05T00:00Z",
        "2020-01-05T00:00Z",
        {"improvement": -0.2},
    )
    assert decision("2020-01-04T00:00Z") == before
    assert (
        decision("2020-01-06T00:00Z")["scores"]["recent_logistic"]
        < before["scores"]["recent_logistic"]
    )
    ablation = replace(policy, include_negative=False)
    assert len(retrieve(store, "stream", "2020-01-04T00:00Z", fp, ablation)["accepted"]) == 1
    later = retrieve(store, "stream", "2020-01-06T00:00Z", fp, ablation)
    assert not later["accepted"]
    assert later["rejected"][0]["reason"] == "negative experience excluded by ablation"
    store.close()


def test_observation_budget_prevents_candidate_training(tmp_path, monkeypatch):
    import darwin.adaptation.engine as engine
    from darwin.memory.research import run_memory_research

    data = generate(9000, 0.05, 42, 1)

    def t(i):
        return data.timestamp.iloc[i].isoformat()

    r = replace(
        request(),
        historical_end=t(1999),
        fit_cutoff=t(3999),
        requested_at=t(3999),
        calibration_cutoff=t(4999),
        threshold_cutoff=t(5999),
        comparison_cutoff=t(7999),
        min_total=200,
        min_positive=5,
        min_negative=30,
        permitted_strategies=("none", "full_logistic"),
    )
    champion = engine.train_model("logistic", data.iloc[:1900], 42)
    monkeypatch.setattr(
        engine, "train_model", lambda *a, **kw: pytest.fail("budget must prevent training")
    )
    store = MemoryStore(tmp_path / "memory.sqlite")
    current = fingerprint(data, r.requested_at, "logistic")
    policy = RetrievalPolicy(scales=dict.fromkeys(current.values, 1.0))
    _, report, decision = run_memory_research(
        r,
        data,
        champion,
        "logistic",
        0.5,
        r.comparison_cutoff,
        tmp_path / "runs",
        store,
        "stream",
        policy,
        1,
        max_training_observations=0,
    )
    assert report["champion_unchanged"]
    assert decision["ranking"]["skipped"][0]["reason"] == "estimated training-observation budget"
    assert not report["candidates"]
    store.close()
