"""Memory CLI outputs and authorization boundaries."""

import json
import sys
from dataclasses import asdict

import pytest

from darwin.adaptation.contracts import Request
from darwin.data import generate
from darwin.memory import cli
from darwin.memory.store import MemoryStore


def test_fingerprint_inspect_and_exclusive_export(tmp_path, monkeypatch, capsys):
    data = tmp_path / "input.csv"
    output = tmp_path / "fingerprint.json"
    generate(500, seed=9, delay_hours=1).to_csv(data, index=False)
    args = [
        "memory",
        "fingerprint",
        str(data),
        "--cutoff",
        "2020-01-01T06:00:00Z",
        "--family",
        "logistic",
        "--output",
        str(output),
    ]
    monkeypatch.setattr(sys, "argv", args)
    cli.main()
    assert json.loads(output.read_text(encoding="utf-8"))["version"] == "darwin-environment-v1"
    with pytest.raises(FileExistsError):
        cli.main()
    db = tmp_path / "memory.sqlite"
    store = MemoryStore(db)
    store.close()
    monkeypatch.setattr(
        sys, "argv", ["memory", "inspect", str(db), "--stream", "a", "--as-of", "2020-01-02T00:00Z"]
    )
    cli.main()
    assert json.loads(capsys.readouterr().out) == []


def test_cli_denies_unauthorized_experiment_before_loading(tmp_path, monkeypatch):
    import joblib

    r = Request(
        champion_id="c",
        operator="",
        authorization_reason="",
        trigger_source="detector",
        historical_end="2020-01-01T00:00Z",
        fit_cutoff="2020-01-01T01:00Z",
        requested_at="2020-01-01T01:00Z",
        calibration_cutoff="2020-01-01T02:00Z",
        threshold_cutoff="2020-01-01T03:00Z",
        comparison_cutoff="2020-01-01T04:00Z",
        permitted_strategies=("none",),
    )
    spec = tmp_path / "request.json"
    spec.write_text(json.dumps(asdict(r)), encoding="utf-8")
    monkeypatch.setattr(joblib, "load", lambda *a, **kw: pytest.fail("unauthorized model load"))
    monkeypatch.setattr(
        sys,
        "argv",
        [
            "memory",
            "experiment",
            str(spec),
            "missing.csv",
            "missing.joblib",
            str(tmp_path / "memory.sqlite"),
            "missing-scales.json",
            "--stream",
            "a",
            "--family",
            "logistic",
            "--threshold",
            "0.5",
            "--observed-at",
            r.comparison_cutoff,
            "--budget",
            "1",
            "--output",
            str(tmp_path),
            "--trust-artifact",
        ],
    )
    with pytest.raises(SystemExit, match="authorisation required"):
        cli.main()
    assert (tmp_path / "memory-request-audit.jsonl").exists()
    assert not (tmp_path / "memory.sqlite").exists()
