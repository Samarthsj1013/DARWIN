"""Phase 4.6 experiments: development, frozen final, and reproducibility."""

import argparse
import json
import time
import uuid
from pathlib import Path

import numpy as np
import phase45_study as prior
from scipy.special import expit
from scipy.stats import ks_2samp
from sklearn.metrics import roc_auc_score

from darwin.calibration_study import calibration_experiment
from darwin.concept_monitor import DualMonitor, conditional_comparison
from darwin.core.diagnostics import environment_info
from darwin.phase3 import choose_champion
from darwin.scenarios import Scenario, make_scenario, score


def forensic():
    old = Path("artifacts/outputs/phase45-final-706867b7bdc3440b92214ffad46cdf18/results.json")
    # Snapshot execution receives this historical artifact path through an explicit CLI argument.
    return old


def audit(old_rows):
    records = []
    for saved in old_rows:
        if saved["scenario"] != "concept":
            continue
        spec = Scenario(**saved["scenario_config"])
        data, _ = make_scenario(spec)
        model, _ = choose_champion(data, spec)
        evaluation = data.iloc[spec.train_size + spec.validation_size :].copy()
        pred = model.predict_proba(evaluation[prior.FEATURES])[:, 1]
        before = evaluation.iloc[: spec.onset]
        after = evaluation.iloc[spec.onset :]
        train_score = score(data.iloc[: spec.train_size]).to_numpy()
        low, high = -30.0, 10.0
        for _ in range(80):
            mid = (low + high) / 2
            if expit(train_score + mid).mean() < 0.05:
                low = mid
            else:
                high = mid
        post = after.copy()
        base = expit(score(post).to_numpy() + mid)
        effect = -2 * np.log1p(post.amount / (post.historical_spend + 1)).to_numpy() + 1
        changed = expit(score(post).to_numpy() + mid + effect)
        decisions = saved["decisions"]
        between = [
            d
            for d in decisions
            if 2500
            <= int(
                (
                    np.datetime64(d["time"].replace("+00:00", ""))
                    - np.datetime64(saved["evaluation_start"].replace("+00:00", ""))
                )
                / np.timedelta64(1, "m")
            )
            <= 3500
        ]
        auc_drops = [
            x["performance"]["auc_drop"]
            for x in between
            if x["performance"]["auc_drop"] is not None
        ]
        records.append(
            {
                "seed": spec.seed,
                "onset": spec.onset,
                "intensity": spec.intensity,
                "prevalence_pre": float(before.fraud.mean()),
                "prevalence_post": float(after.fraud.mean()),
                "expected_conditional_abs_change_mean": float(np.abs(changed - base).mean()),
                "expected_prevalence_on_post_features": float(base.mean()),
                "expected_post_prevalence": float(changed.mean()),
                "amount_ks": float(ks_2samp(before.amount, after.amount).statistic),
                "prediction_ks": float(ks_2samp(pred[: spec.onset], pred[spec.onset :]).statistic),
                "retrospective_auc_pre": float(roc_auc_score(before.fraud, pred[: spec.onset])),
                "retrospective_auc_post": float(roc_auc_score(after.fraud, pred[spec.onset :])),
                "snapshots_within_tolerance": [
                    {
                        "time": d["time"],
                        "maturity": d["maturity"],
                        "performance": d["performance"],
                        "families": list(d["families"]),
                        "candidate": d["candidates"]["family"],
                        "assessment": d["assessments"]["family"]["assessment"],
                    }
                    for d in between
                ],
                "max_observable_auc_drop": max(auc_drops) if auc_drops else None,
                "incident": saved["metrics"]["family"]["strict"],
            }
        )
    return records


def power():
    """Independent-window Monte Carlo, not sequential family-wise false-alarm control."""
    rng = np.random.default_rng(46017)
    out = []
    # Bernoulli groups model weak/moderate absolute risk contrasts, balanced reference-score strata.
    for window, duration, delay, missing, scale in [
        (500, 1000, 60, 0, 1),
        (1000, 1000, 60, 0, 1),
        (2000, 1000, 60, 0, 1),
        (1000, 2500, 60, 0, 1),
        (2000, 5000, 60, 0, 1),
        (2000, 10000, 60, 0, 1),
        (1000, 2500, 720, 0, 1),
        (1000, 2500, 60, 0.35, 1),
        (1000, 2500, 60, 0, 0.5),
    ]:
        for changed in (False, True):
            counts = 0
            eligible = 0
            for _ in range(200):
                n = min(window, max(0, duration - delay))
                n = int(n * (1 - missing))
                ref = [
                    {
                        "probability": float(i % 2) * 0.8 + 0.1,
                        "label": int(rng.random() < (0.03 if i % 2 == 0 else 0.07) * scale),
                    }
                    for i in range(2000)
                ]
                cur = [
                    {
                        "probability": float(i % 2) * 0.8 + 0.1,
                        "label": int(
                            rng.random()
                            < ((0.03 if i % 2 == 0 else (0.15 if changed else 0.07)) * scale)
                        ),
                    }
                    for i in range(n)
                ]
                x = conditional_comparison(ref, cur)
                eligible += x["status"] == "adequate"
                counts += x["changed"]
            out.append(
                {
                    "window": window,
                    "postchange_observation": duration,
                    "label_delay_events": delay,
                    "missing_fraction": missing,
                    "prevalence_scale": scale,
                    "changed": changed,
                    "replicates": 200,
                    "eligible": eligible,
                    "detections": counts,
                    "detection_probability": counts / 200,
                }
            )
    return out


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--stage", choices=["development", "final", "repeat"], required=True)
    ap.add_argument("--output", required=True)
    ap.add_argument("--historical", required=True)
    args = ap.parse_args()
    stage = args.stage
    config_path = Path(
        "configs/phase46/" + ("final" if stage == "final" else "development") + ".json"
    )
    config = json.loads(config_path.read_text(encoding="utf-8-sig"))
    paths = sorted(Path("src/darwin").rglob("*.py")) + [
        Path("scripts/phase45_study.py"),
        Path("scripts/phase46_study.py"),
        Path("scripts/phase46_snapshot.py"),
        config_path,
        Path("requirements-lock.txt"),
    ]
    before = prior.fingerprint(paths)
    root = Path(args.output) / ("phase46-" + stage + "-" + uuid.uuid4().hex)
    root.mkdir()
    manifest = {
        "source_before": before,
        "config_sha256": prior.digest(config),
        "configuration": config,
        "environment": environment_info(),
    }
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    if stage == "development":
        historical = json.loads(Path(args.historical).read_text(encoding="utf-8"))
        (root / "audit.json").write_text(json.dumps(audit(historical), indent=2), encoding="utf-8")
        print("forensic audit complete", flush=True)
        (root / "power.json").write_text(json.dumps(power(), indent=2), encoding="utf-8")
        print("power study complete", flush=True)
        cal = [calibration_experiment(seed) for seed in config["seeds"]]
        (root / "calibration.json").write_text(
            json.dumps(cal, indent=2, allow_nan=False), encoding="utf-8"
        )
        design = [
            (name, seed)
            for name in ("stationary", "covariate", "concept")
            for seed in config["seeds"]
        ]
        design += [
            (name, config["seeds"][0])
            for name in config["scenarios"]
            if name not in ("stationary", "covariate", "concept")
        ]
    elif stage == "repeat":
        design = [("stationary", config["seeds"][0])]
    else:
        design = [("stationary", seed) for seed in config["seeds"]]
        design += [
            (name, seed) for name in ("covariate", "concept") for seed in config["seeds"][:10]
        ]
        design += [
            (name, seed) for name in ("gradual", "recurring") for seed in config["seeds"][:3]
        ]
        design += [
            (name, config["seeds"][0])
            for name in ("combined", "weak", "delayed", "missing", "quality")
        ]
    prior.ReliabilityMonitor = DualMonitor
    rows = []
    for name, seed in design:
        start = time.perf_counter()
        row = prior.stream_run(name, seed, config, quality=name == "quality")
        row["runtime_seconds"] = time.perf_counter() - start
        rows.append(row)
        (root / "partial.json").write_text(
            json.dumps(rows, indent=2, default=prior.json_default, allow_nan=False),
            encoding="utf-8",
        )
        print(stage, name, seed, "complete", flush=True)
    manifest["source_after"] = prior.fingerprint(paths)
    manifest["lineage_valid"] = before == manifest["source_after"]
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (root / "results.json").write_text(
        json.dumps(rows, indent=2, default=prior.json_default, allow_nan=False), encoding="utf-8"
    )
    print("RESULT", root, "LINEAGE_VALID", manifest["lineage_valid"], flush=True)
    if not manifest["lineage_valid"]:
        raise RuntimeError("source changed")


if __name__ == "__main__":
    main()
