"""Explicit oracle-assisted controlled adaptation benchmark, not detector triggered."""

import argparse
import csv
import hashlib
import json
import time
import uuid
from pathlib import Path

import joblib
import numpy as np

from darwin.adaptation.contracts import FEATURES, Request, dataset_hash
from darwin.adaptation.engine import model_hash, run_research, score
from darwin.core.diagnostics import environment_info
from darwin.phase3 import choose_champion
from darwin.scenarios import Scenario, make_scenario


def fingerprint(paths):
    return {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in paths}


def benchmark(name, seed, config, output):
    mappings = {
        "stationary": ("stationary", "none"),
        "covariate": ("sudden", "covariate"),
        "concept": ("sudden", "concept"),
        "gradual": ("gradual", "concept"),
        "recurring": ("recurring", "concept"),
        "combined": ("gradual", "combined"),
        "delayed": ("sudden", "concept"),
        "missing": ("sudden", "concept"),
        "insufficient": ("sudden", "concept"),
        "quality": ("sudden", "covariate"),
    }
    pattern, mechanism = mappings[name]
    spec = Scenario(
        name=name,
        pattern=pattern,
        mechanism=mechanism,
        seed=seed,
        train_size=6000,
        validation_size=2000,
        evaluation_size=14000,
        onset=2500,
        duration=1500,
        recurrence=3000,
        label_delay_hours=12 if name == "delayed" else (3 if name == "missing" else 1),
        delay_mode="exponential" if name == "missing" else "fixed",
        missing_fraction=0.35 if name == "missing" else 0,
    )
    frame, _ = make_scenario(spec)
    champion, meta = choose_champion(frame, spec)
    if name == "quality":
        frame.loc[frame.index[10500:], "amount"] = np.nan
    champion_before = model_hash(champion)

    def at(i):
        return frame.timestamp.iloc[i].isoformat()

    family = meta["model_id"]
    alternate = "forest" if family == "logistic" else "logistic"
    request = Request(
        champion_id=meta["model_version"],
        operator="preauthorized research protocol",
        authorization_reason="predefined offline controlled experiment",
        trigger_source="experimental",
        experimental_trigger_enabled=True,
        mode="offline_research",
        historical_end=at(7999),
        fit_cutoff=at(14499),
        requested_at=at(14499),
        calibration_cutoff=at(15499),
        threshold_cutoff=at(16499),
        comparison_cutoff=at(18499),
        permitted_strategies=(
            "none",
            "full_" + family,
            "recent_" + family,
            "incremental_sgd",
            "threshold",
            "sigmoid",
            "alternative_" + alternate,
        ),
        objective=config["objective"],
        min_total=100000 if name == "insufficient" else config["min_total"],
        min_positive=config["min_positive"],
        min_negative=config["min_negative"],
        min_improvement=config["min_improvement"],
        train_budget=config["train_budget"],
        evaluation_budget=config["evaluation_budget"],
        recent_count=config["recent_count"],
        seed=seed,
        compute_weight=config["compute_weight"],
        label_horizon_hours=config["label_horizon_hours"],
        min_label_coverage=config["min_label_coverage"],
    )
    started = time.perf_counter()
    run_dir, report = run_research(
        request,
        frame,
        champion,
        family,
        meta["threshold_selection"]["threshold"],
        request.comparison_cutoff,
        output,
    )
    elapsed = time.perf_counter() - started
    result = {
        "scenario": name,
        "seed": seed,
        "trigger": "oracle-assisted predeclared research, not detector-triggered",
        "dataset_sha256": dataset_hash(frame),
        "champion_sha256": champion_before,
        "champion_unchanged": champion_before == model_hash(champion),
        "status": report["status"],
        "recommendation": report["recommendation"],
        "report_path": str(run_dir / "report.json"),
        "runtime_seconds": elapsed,
        "champion_metrics": report.get("champion_metrics"),
        "candidates": report["candidates"],
    }
    # This is a strictly later retrospective window and is never passed to recommendation.
    if report["status"] == "completed":
        later = frame.iloc[18500:].copy()
        later = later[later.label_available_at.notna()]
        if len(later) and later.fraud.nunique() == 2 and not later[FEATURES].isna().any().any():
            prevalence = float(frame.iloc[:8000].fraud.mean())
            result["retrospective_champion"] = score(
                champion, later, meta["threshold_selection"]["threshold"], request, prevalence
            )
            selected = report["recommendation"]
            if isinstance(selected, dict):
                candidate = next(
                    (
                        x
                        for x in report["candidates"]
                        if x.get("candidate_id") == selected["candidate_id"]
                    ),
                    None,
                )
                if candidate and candidate.get("artifact_path"):
                    # Artifacts were generated by this process in a private local output folder.
                    model = joblib.load(candidate["artifact_path"])
                    result["retrospective_candidate"] = score(
                        model, later, candidate["threshold"], request, prevalence
                    )
    return result


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--stage", choices=["development", "final", "repeat"], required=True)
    p.add_argument("--output", required=True)
    args = p.parse_args()
    cfg = Path(
        "configs/phase5/maturity_" + ("final" if args.stage == "final" else "development") + ".json"
    )
    config = json.loads(cfg.read_text(encoding="utf-8-sig"))
    paths = sorted(Path("src/darwin").rglob("*.py")) + [
        Path("scripts/phase5_maturity_study.py"),
        Path("scripts/phase5_maturity_snapshot.py"),
        cfg,
        Path("requirements-lock.txt"),
    ]
    before = fingerprint(paths)
    root = Path(args.output) / ("phase5-maturity-" + args.stage + "-" + uuid.uuid4().hex)
    root.mkdir(parents=True, exist_ok=False)
    man = {
        "protocol": config["protocol"],
        "config": config,
        "source_before": before,
        "configuration_sha256": hashlib.sha256(
            json.dumps(config, sort_keys=True).encode()
        ).hexdigest(),
        "environment": environment_info(),
    }
    (root / "manifest.json").write_text(json.dumps(man, indent=2), encoding="utf-8")
    if args.stage == "repeat":
        design = [("stationary", config["seeds"][0])]
    else:
        design = [(name, seed) for name in config["core_scenarios"] for seed in config["seeds"]]
        design += [(name, config["seeds"][0]) for name in config["supplemental_scenarios"]]
    rows = []
    for name, seed in design:
        result = benchmark(name, seed, config, root / "experiments")
        rows.append(result)
        (root / "partial.json").write_text(
            json.dumps(rows, indent=2, default=str, allow_nan=False), encoding="utf-8"
        )
        print(args.stage, name, seed, result["status"], flush=True)
    man["source_after"] = fingerprint(paths)
    man["lineage_valid"] = man["source_before"] == man["source_after"]
    (root / "manifest.json").write_text(json.dumps(man, indent=2), encoding="utf-8")
    (root / "results.json").write_text(
        json.dumps(rows, indent=2, default=str, allow_nan=False), encoding="utf-8"
    )
    with (root / "summary.csv").open("x", encoding="utf-8", newline="") as f:
        w = csv.DictWriter(
            f,
            fieldnames=[
                "scenario",
                "seed",
                "status",
                "champion_unchanged",
                "runtime_seconds",
                "report_path",
            ],
        )
        w.writeheader()
        w.writerows([{k: r[k] for k in w.fieldnames} for r in rows])
    print("RESULT", root, "LINEAGE_VALID", man["lineage_valid"], flush=True)
    if not man["lineage_valid"]:
        raise RuntimeError("benchmark source changed")


if __name__ == "__main__":
    main()
