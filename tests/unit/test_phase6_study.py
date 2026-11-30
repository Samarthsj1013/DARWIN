"""Checkpoint recovery must not overwrite or rerun completed stream work."""

import importlib.util
import json
import sys

import pytest


def test_study_resumes_completed_streams(tmp_path, monkeypatch):
    spec = importlib.util.spec_from_file_location("phase6_study_test", "scripts/phase6_study.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    config = {
        "stage": "test",
        "methods": ["euclidean"],
        "scenarios": ["a", "b"],
        "seeds": [1],
        "policies": ["static"],
    }
    config_path = tmp_path / "config.json"
    config_path.write_text(json.dumps(config), encoding="utf-8")
    calls = []
    interrupted = [True]

    def stream(name, seed, config, root, method):
        calls.append(name)
        if name == "b" and interrupted[0]:
            raise RuntimeError("simulated interruption")
        return [
            {
                "scenario": name,
                "seed": seed,
                "method": method,
                "policy": "static",
                "episode": episode,
                "status": "champion retained",
                "champion_unchanged": True,
                "actual_seconds": 0.0,
            }
            for episode in (0, 1)
        ]

    monkeypatch.setattr(module, "one_stream", stream)
    monkeypatch.setattr(
        sys, "argv", ["study", "--config", str(config_path), "--output", str(tmp_path)]
    )
    with pytest.raises(RuntimeError, match="simulated interruption"):
        module.main()
    root = next(tmp_path.glob("p6-*"))
    assert len(list((root / "checkpoints").glob("*.json"))) == 1
    interrupted[0] = False
    monkeypatch.setattr(
        sys,
        "argv",
        ["study", "--config", str(config_path), "--output", str(tmp_path), "--resume", str(root)],
    )
    module.main()
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    assert manifest["complete"] and manifest["lineage_valid"]
    assert len(json.loads((root / manifest["results_file"]).read_text(encoding="utf-8"))) == 4
    assert calls == ["a", "b", "b"]
