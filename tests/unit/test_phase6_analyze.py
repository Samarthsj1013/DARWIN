"""Analysis uses only complete verified outputs and pairs matching seeds."""

import importlib.util
import json
import sys

import pytest


def test_analysis_requires_lineage_and_pairs_seed_costs(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location(
        "phase6_analyze_test", "scripts/phase6_analyze.py"
    )
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    manifest = {"complete": True, "lineage_valid": False, "results_file": "results.json"}
    (tmp_path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    rows = []
    for scenario in ("recurring_concept", "recurring_covariate"):
        for policy, elapsed in (("budget", 2.0), ("reuse", 1.0)):
            rows.append(
                {
                    "scenario": scenario,
                    "seed": 1,
                    "episode": 0,
                    "policy": policy,
                    "status": "completed",
                    "champion_unchanged": True,
                    "actual_seconds": elapsed,
                    "recommendation": "champion retained",
                    "later_champion": {"average_precision": 0.2},
                    "candidates": [],
                    "decision": {},
                }
            )
    (tmp_path / "results.json").write_text(json.dumps(rows), encoding="utf-8")
    output = tmp_path / "analysis.json"
    monkeypatch.setattr(sys, "argv", ["analyze", str(tmp_path), "--output", str(output)])
    with pytest.raises(ValueError, match="fingerprint"):
        module.main()
    manifest["lineage_valid"] = True
    (tmp_path / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
    module.main()
    result = json.loads(output.read_text(encoding="utf-8"))
    assert result["core_paired"]["mean_cost_difference"] == 1.0
    assert result["core_paired"]["mean_later_ap_difference"] == 0.0
    with pytest.raises(FileExistsError):
        module.main()
