"""Phase 4.5 matched-stream development and frozen reliability study."""

import argparse
import hashlib
import io
import json
import time
import uuid
from dataclasses import asdict
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from darwin.calibration_study import calibration_experiment
from darwin.core.diagnostics import environment_info
from darwin.data import CATEGORICAL, NUMERIC
from darwin.drift_benchmark import episodes
from darwin.phase3 import choose_champion, json_default
from darwin.phase4 import CachedScores
from darwin.reliability import ReliabilityMonitor
from darwin.scenarios import Scenario, make_scenario
from darwin.streaming import Replay
from darwin.strict_matching import incident_indices, strict_match

FEATURES = NUMERIC + CATEGORICAL


def fingerprint(paths):
    return {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}


def digest(obj):
    return hashlib.sha256(
        json.dumps(obj, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def stream_run(name, seed, config, quality=False):
    spec = {
        "stationary": ("stationary", "none"),
        "covariate": ("sudden", "covariate"),
        "concept": ("sudden", "concept"),
        "gradual": ("gradual", "concept"),
        "incremental": ("incremental", "covariate"),
        "recurring": ("recurring", "concept"),
        "combined": ("gradual", "combined"),
        "weak": ("sudden", "covariate"),
        "delayed": ("sudden", "concept"),
        "missing": ("sudden", "concept"),
        "quality": ("sudden", "covariate"),
    }
    pattern, mechanism = spec[name]
    d = config["dataset"]
    scenario = Scenario(
        name=name,
        pattern=pattern,
        mechanism=mechanism,
        seed=seed,
        train_size=d["train_size"],
        validation_size=d["validation_size"],
        evaluation_size=d["evaluation_size"],
        onset=d["onset"],
        duration=d["duration"],
        recurrence=600,
        monitoring_every=250,
        window_count=500,
        window_hours=8,
        intensity=0.35 if name == "weak" else 1,
        label_delay_hours=12 if name == "delayed" else (3 if name == "missing" else 1),
        missing_fraction=0.35 if name == "missing" else 0,
        delay_mode="exponential" if name == "missing" else "fixed",
        affected_feature="frequency" if name == "incremental" else "amount",
    )
    data, oracle = make_scenario(scenario)
    model, meta = choose_champion(data, scenario)
    val = data.iloc[scenario.train_size : scenario.train_size + scenario.validation_size]
    cutoff = val.timestamp.max()
    available = val[val.label_available_at <= cutoff]
    refprob = model.predict_proba(available[FEATURES])[:, 1]
    ref_aged = val[
        val.timestamp <= cutoff - pd.Timedelta(hours=config["maturity"]["horizon_hours"])
    ]
    matured = ref_aged[
        ref_aged.label_available_at
        <= ref_aged.timestamp + pd.Timedelta(hours=config["maturity"]["horizon_hours"])
    ]
    refrecords = [
        {"label": int(y), "probability": float(p)}
        for y, p in zip(
            matured.fraud,
            model.predict_proba(matured[FEATURES])[:, 1] if len(matured) else [],
            strict=True,
        )
    ]
    monitor = ReliabilityMonitor(
        available[FEATURES].to_dict("records"),
        refprob,
        available.fraud,
        refrecords,
        meta["threshold_selection"]["threshold"],
        config,
        reference_coverage=len(matured) / len(ref_aged) if len(ref_aged) else 0.0,
    )
    evaluation = data.iloc[scenario.train_size + scenario.validation_size :].copy()
    if quality:
        evaluation.loc[evaluation.index[scenario.onset :], "amount"] = np.nan
    tx = evaluation[["transaction_id", "timestamp", *FEATURES]].copy()
    labels = evaluation[["transaction_id", "fraud", "label_available_at"]].copy()
    score = model.predict_proba(tx[FEATURES])[:, 1]
    replay = Replay(
        CachedScores(score),
        meta["model_id"],
        meta["threshold_selection"]["threshold"],
        tx.timestamp.min(),
        tx.timestamp.max(),
        interval_minutes=250,
        model_version=meta["model_version"],
        observer=monitor,
        window_count=500,
        window_hours=8,
    ).run(tx, labels)
    start = tx.timestamp.min()
    end = len(tx) - 1
    onsets = episodes(oracle)
    arrivals = [
        {
            "event": int((row.timestamp - start).total_seconds() // 60),
            "arrival": int((row.label_available_at - start).total_seconds() // 60),
        }
        for row in evaluation.itertuples()
        if pd.notna(row.label_available_at)
    ]
    original = monitor.original.incidents.history + (
        [monitor.original.incidents.active] if monitor.original.incidents.active else []
    )
    strategies = {
        "original": original,
        **{name: state["incidents"] for name, state in monitor.states.items()},
    }
    metrics = {}
    for strategy_name, incidents in strategies.items():
        indexed = incident_indices(incidents, start)
        strict = strict_match(onsets, indexed, end, config["matching_horizon"], arrivals)
        metrics[strategy_name] = {
            "strict": strict,
            "incident_count": len(incidents),
            "incidents": incidents,
        }
    # Individual baselines are event alarms, not aggregate incidents.
    for method, signal in (("ks", "amount"), ("adwin", "probability")):
        alerts = sorted(
            {
                int((pd.Timestamp(e["timestamp"]) - start).total_seconds() // 60)
                for e in monitor.original.observations
                if e["detector"] == method and e["signal"] == signal and e["state"] == "detection"
            }
        )
        metrics[method + "_" + signal] = {
            "strict": strict_match(
                onsets,
                [{"first_index": a, "confirmation_index": a} for a in alerts],
                end,
                config["matching_horizon"],
                arrivals,
            ),
            "incident_count": len(alerts),
        }
    serialized = io.BytesIO()
    joblib.dump(model, serialized)
    dataset_hash = hashlib.sha256(data.to_csv(index=False).encode()).hexdigest()
    return {
        "scenario": name,
        "seed": seed,
        "scenario_config": asdict(scenario),
        "model": meta,
        "model_artifact_sha256": hashlib.sha256(serialized.getvalue()).hexdigest(),
        "dataset_sha256": dataset_hash,
        "reference_maturity": {"eligible": len(ref_aged), "observed": len(matured)},
        "received": len(replay.received),
        "evaluation_start": start.isoformat(),
        "metrics": metrics,
        "decisions": monitor.decisions,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("config")
    parser.add_argument("--output", default="artifacts/outputs")
    parser.add_argument("--repeat-seed", type=int)
    args = parser.parse_args()
    config_path = Path(args.config)
    config = json.loads(config_path.read_text(encoding="utf-8"))
    stage = config["partition"]
    source_paths = sorted(Path("src/darwin").rglob("*.py")) + [
        Path("scripts/phase45_study.py"),
        Path("scripts/phase45_report.py"),
        Path("scripts/phase45_snapshot.py"),
        Path("configs/phase45/phase4_baseline.json"),
        config_path,
        Path("requirements-lock.txt"),
    ]
    before = fingerprint(source_paths)
    root = Path(args.output) / ("phase45-" + stage + "-" + uuid.uuid4().hex)
    root.mkdir(parents=True, exist_ok=False)
    manifest = {
        "source_before": before,
        "config_sha256": digest(config),
        "protocol": config["protocol_version"],
        "environment": environment_info(),
        "configuration": config,
    }
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    if args.repeat_seed is not None:
        design = [("stationary", args.repeat_seed)]
    elif stage == "development":
        design = [
            (name, seed)
            for name in ("stationary", "covariate", "concept")
            for seed in config["seeds"]
        ]
    else:
        design = [("stationary", seed) for seed in config["seeds"]]
        design += [
            (name, seed) for name in ("covariate", "concept") for seed in config["seeds"][:5]
        ]
        design += [
            (name, config["seeds"][0])
            for name in (
                "gradual",
                "incremental",
                "recurring",
                "combined",
                "weak",
                "delayed",
                "missing",
                "quality",
            )
        ]
    calibration_result = calibration_experiment(config["seeds"][0])
    (root / "calibration.json").write_text(
        json.dumps(calibration_result, indent=2, allow_nan=False), encoding="utf-8"
    )
    output = []
    for name, seed in design:
        t = time.perf_counter()
        run = stream_run(name, seed, config, quality=name == "quality")
        run["runtime_seconds"] = time.perf_counter() - t
        output.append(run)
        (root / "partial.json").write_text(
            json.dumps(output, indent=2, default=json_default, allow_nan=False), encoding="utf-8"
        )
        print(f"{stage} {name} seed {seed} complete", flush=True)
    after = fingerprint(source_paths)
    manifest["source_after"] = after
    manifest["lineage_valid"] = before == after
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (root / "results.json").write_text(
        json.dumps(output, indent=2, default=json_default, allow_nan=False), encoding="utf-8"
    )
    print("RESULT", root, "LINEAGE_VALID", manifest["lineage_valid"], flush=True)
    if not manifest["lineage_valid"]:
        raise RuntimeError("source or configuration changed during execution")


if __name__ == "__main__":
    main()
