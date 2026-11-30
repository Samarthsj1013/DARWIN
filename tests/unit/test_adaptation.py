"""Safety and temporal isolation for the offline adaptation prototype."""

from dataclasses import replace

import joblib
import pandas as pd
import pytest

from darwin.adaptation.contracts import Request, partitions
from darwin.adaptation.engine import (
    incremental_candidate,
    model_hash,
    run_research,
    train_model,
    verify_artifact,
)
from darwin.data import generate


@pytest.fixture(scope="module")
def sample():
    df = generate(9000, 0.05, 42, 1, signal="moderate")

    def t(i):
        return df.timestamp.iloc[i].isoformat()

    request = Request(
        champion_id="champion",
        operator="researcher",
        authorization_reason="offline study",
        trigger_source="operator",
        historical_end=t(1999),
        fit_cutoff=t(3999),
        requested_at=t(3999),
        calibration_cutoff=t(4999),
        threshold_cutoff=t(5999),
        comparison_cutoff=t(7999),
        permitted_strategies=(
            "none",
            "full_logistic",
            "recent_logistic",
            "incremental_sgd",
            "threshold",
            "sigmoid",
        ),
        mode="offline_research",
        min_total=200,
        min_positive=5,
        min_negative=30,
        train_budget=4,
        evaluation_budget=8,
        seed=42,
    )
    historical = df.iloc[:1940]
    return df, request, train_model("logistic", historical, 42)


def test_unauthorized_detector_cannot_train(sample, tmp_path, monkeypatch):
    df, r, champion = sample
    import darwin.adaptation.engine as engine

    monkeypatch.setattr(engine, "train_model", lambda *args: pytest.fail("training must not run"))
    root, report = run_research(
        replace(r, mode="observation_only", trigger_source="detector"),
        df,
        champion,
        "logistic",
        0.5,
        r.comparison_cutoff,
        tmp_path,
    )
    assert report["status"] == "authorisation required"
    assert (root / "audit.jsonl").exists()
    root, report = run_research(
        replace(r, trigger_source="experimental", experimental_trigger_enabled=False),
        df,
        champion,
        "logistic",
        0.5,
        r.comparison_cutoff,
        tmp_path,
    )
    assert report["status"] == "authorisation required"


def test_temporal_isolation(sample):
    df, r, _ = sample
    initial, _ = partitions(df, r, r.fit_cutoff)
    changed = df.copy()
    changed.loc[changed.timestamp > pd.Timestamp(r.fit_cutoff), "fraud"] = (
        1 - changed.loc[changed.timestamp > pd.Timestamp(r.fit_cutoff), "fraud"]
    )
    changed.loc[changed.label_available_at > pd.Timestamp(r.fit_cutoff), "fraud"] = (
        1 - changed.loc[changed.label_available_at > pd.Timestamp(r.fit_cutoff), "fraud"]
    )
    new, _ = partitions(changed, r, r.fit_cutoff)
    for part in ("historical", "adaptation"):
        pd.testing.assert_frame_equal(initial[part], new[part])
    assert initial["comparison"].empty
    assert set(initial["historical"].transaction_id).isdisjoint(
        initial["adaptation"].transaction_id
    )


def test_end_to_end_candidates_and_final_label_isolation(sample, tmp_path):
    df, r, champion = sample
    before = model_hash(champion)
    root, report = run_research(r, df, champion, "logistic", 0.5, r.comparison_cutoff, tmp_path)
    assert report["status"] == "completed", report
    assert report["champion_unchanged"] and model_hash(champion) == before
    times = [pd.Timestamp(row["at"]) for row in report["lifecycle"]]
    assert times == sorted(times)
    assert report["champion_metrics"]["n"] == report["partitions"]["comparison"]["eligible"]
    assert {
        "full_logistic",
        "recent_logistic",
        "incremental_sgd",
        "incremental_baseline",
        "threshold",
        "sigmoid",
    } <= {c["strategy"] for c in report["candidates"]}
    assert all(
        c.get("comparison_ids_sha256", report["comparison_ids_sha256"])
        == report["comparison_ids_sha256"]
        for c in report["candidates"]
    )
    threshold = next(c for c in report["candidates"] if c["strategy"] == "threshold")
    assert threshold["model_sha256"] == before
    assert (
        threshold["metrics"]["average_precision"] == report["champion_metrics"]["average_precision"]
    )
    assert threshold["metrics"]["roc_auc"] == report["champion_metrics"]["roc_auc"]
    for c in report["candidates"]:
        if "artifact_path" in c:
            assert verify_artifact(c["artifact_path"], c["artifact_sha256"])
    changed = df.copy()
    mask = changed.timestamp > pd.Timestamp(r.comparison_cutoff)
    changed.loc[mask, "fraud"] = 1 - changed.loc[mask, "fraud"]
    _, other = run_research(r, changed, champion, "logistic", 0.5, r.comparison_cutoff, tmp_path)
    assert (
        report["champion_metrics"]["average_precision"]
        == other["champion_metrics"]["average_precision"]
    )
    assert [(c["strategy"], c.get("primary_improvement")) for c in report["candidates"]] == [
        (c["strategy"], c.get("primary_improvement")) for c in other["candidates"]
    ]
    assert (root / "report.json").exists()


def test_deferral_budget_and_quality(sample, tmp_path):
    df, r, champion = sample
    _, rep = run_research(r, df, champion, "logistic", 0.5, r.threshold_cutoff, tmp_path)
    assert rep["status"] == "deferred until labels arrive"
    _, rep = run_research(
        replace(r, quality_ok=False), df, champion, "logistic", 0.5, r.comparison_cutoff, tmp_path
    )
    assert rep["status"] == "data quality remediation required"
    _, rep = run_research(
        replace(r, train_budget=0, evaluation_budget=1),
        df,
        champion,
        "logistic",
        0.5,
        r.comparison_cutoff,
        tmp_path,
    )
    assert any(c["status"] == "budget exceeded" for c in rep["candidates"])
    assert rep["recommendation"] == "champion retained"


def test_incremental_duplicate_update_and_artifact_verification(sample, tmp_path):
    df, r, _ = sample
    pieces, _ = partitions(df, r, r.fit_cutoff)
    historical = pieces["historical"]
    new = pieces["adaptation"]
    base, updated, info = incremental_candidate(historical, new, 42)
    assert info["update_n"] == len(new) and model_hash(base) != model_hash(updated)
    with pytest.raises(ValueError):
        incremental_candidate(historical, pd.concat([new, new.iloc[:1]]), 42)
    path = tmp_path / "model.joblib"
    joblib.dump(base, path)
    assert not verify_artifact(path, "0" * 64)


def test_cli_invalid_request_is_audited(tmp_path):
    import json
    import subprocess
    import sys

    spec = tmp_path / "bad.json"
    spec.write_text("{}", encoding="utf-8")
    audit = tmp_path / "audit.jsonl"
    process = subprocess.run(
        [
            sys.executable,
            "-m",
            "darwin.adaptation.cli",
            "request",
            str(spec),
            str(tmp_path / "request.json"),
            "--audit",
            str(audit),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert process.returncode != 0
    assert json.loads(audit.read_text(encoding="utf-8"))["status"] == "invalid request"
    assert not (tmp_path / "request.json").exists()


def test_equal_age_label_maturity_and_coverage(sample, tmp_path, monkeypatch):
    df, request, champion = sample
    late = df.copy()
    period = (late.timestamp > pd.Timestamp(request.historical_end)) & (
        late.timestamp <= pd.Timestamp(request.fit_cutoff) - pd.Timedelta(hours=3)
    )
    selected = late.index[period]
    late.loc[selected[: int(len(selected) * 0.3)], "label_available_at"] = pd.NaT
    parts, details = partitions(late, request, request.fit_cutoff)
    assert details["adaptation"]["coverage"] < request.min_label_coverage
    assert details["adaptation"]["maturity_status"] == "incomplete_or_insufficient"
    assert details["adaptation"]["unobserved_within_horizon"] > 0
    assert len(parts["adaptation"]) == details["adaptation"]["eligible"]
    import darwin.adaptation.engine as engine

    monkeypatch.setattr(engine, "train_model", lambda *args: pytest.fail("must not fit"))
    _, report = run_research(
        request, late, champion, "logistic", 0.5, request.comparison_cutoff, tmp_path
    )
    assert report["status"] == "insufficient evidence"
    assert report["recommendation"] == "champion retained"


def test_labels_arriving_after_equal_horizon_are_not_used(sample):
    df, request, _ = sample
    delayed = df.copy()
    row = delayed.index[delayed.timestamp == pd.Timestamp(request.historical_end)][0]
    delayed.loc[row, "label_available_at"] = delayed.loc[row, "timestamp"] + pd.Timedelta(hours=4)
    parts, details = partitions(delayed, request, request.fit_cutoff)
    assert delayed.loc[row, "transaction_id"] not in set(parts["historical"].transaction_id)
    assert details["historical"]["unobserved_within_horizon"] == 1


def test_strategy_contracts_and_incompatible_champion(sample, tmp_path):
    from darwin.adaptation.strategies import CATALOG

    df, request, champion = sample
    assert CATALOG["incremental_sgd"].generation_method == "initialize and partial_fit SGD"
    assert "forest" not in CATALOG["full_logistic"].supported_champions
    wrong = replace(request, permitted_strategies=("none", "full_forest"))
    _, result = run_research(
        wrong, df, champion, "logistic", 0.5, wrong.comparison_cutoff, tmp_path
    )
    assert result["status"] == "completed"
    assert result["candidates"][0]["status"] == "incompatible model or data"
    assert result["recommendation"] == "champion retained"
