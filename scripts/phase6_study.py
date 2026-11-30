"""Bounded explicitly authorized Phase 6 recurring-stream experiments."""

import argparse
import csv
import hashlib
import json
import time
import uuid
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from darwin.adaptation.contracts import FEATURES, Request, dataset_hash
from darwin.adaptation.engine import model_hash, score, train_model
from darwin.memory.fingerprint import fingerprint
from darwin.memory.research import run_memory_research
from darwin.memory.retrieval import RetrievalPolicy
from darwin.memory.store import MemoryStore
from darwin.scenarios import Scenario, make_scenario


def hashes(paths):
    return {str(path): hashlib.sha256(path.read_bytes()).hexdigest() for path in paths}


def environment(name, seed):
    settings = {
        "stationary": ("stationary", "none"),
        "recurring_concept": ("recurring", "concept"),
        "recurring_covariate": ("recurring", "covariate"),
        "recurring_combined": ("recurring", "combined"),
        "gradual": ("stationary", "none"),
        "unseen": ("sudden", "concept"),
        "similar": ("stationary", "none"),
        "abca": ("stationary", "none"),
        "delayed": ("recurring", "concept"),
        "missing": ("recurring", "concept"),
    }
    pattern, mechanism = settings[name]
    spec = Scenario(
        name=name,
        pattern=pattern,
        mechanism=mechanism,
        seed=seed,
        train_size=4000,
        validation_size=500,
        evaluation_size=11500,
        onset=1000,
        recurrence=4000,
        duration=2000,
        intensity=0.65 if name == "similar" else 1.0,
        label_delay_hours=12 if name == "delayed" else 1,
        missing_fraction=0,
    )
    frame, _ = make_scenario(spec)
    # A-B-C-A uses three distinct strengths, with the schedule confined to data generation.
    if name in {"abca", "gradual", "similar"}:
        from scipy.special import expit

        from darwin.scenarios import score

        start = 4500
        features = frame.iloc[start:]
        raw = score(features).to_numpy()
        initial = score(frame.iloc[:4000]).to_numpy()
        lo, hi = -30.0, 10.0
        for _ in range(80):
            mid = (lo + hi) / 2
            if expit(initial + mid).mean() < 0.05:
                lo = mid
            else:
                hi = mid
        strength = np.select(
            [np.arange(len(raw)) < 1000, np.arange(len(raw)) < 4000, np.arange(len(raw)) < 7000],
            [0.0, 1.0, 0.5],
            default=0.0,
        )
        if name == "similar":
            index = np.arange(len(raw))
            strength = np.select(
                [index < 1000, index < 4000, index < 7000], [0.0, 1.0, 0.0], default=0.65
            )
        if name == "gradual":
            index = np.arange(len(raw))
            strength = np.clip((index - 1000) / 1500, 0, 1) * np.clip((8500 - index) / 2000, 0, 1)
        risk = (
            raw
            + mid
            + strength
            * (
                -2
                * np.log1p(features.amount.to_numpy() / (features.historical_spend.to_numpy() + 1))
                + 1.8
            )
        )
        frame.loc[frame.index[start:], "fraud"] = (
            np.random.default_rng(seed + 90000).random(len(raw)) < expit(risk)
        ).astype(int)
    if name == "missing":
        rng = np.random.default_rng(seed + 91000)
        selected = (
            (frame.channel == "online")
            & (rng.random(len(frame)) < 0.75)
            & (np.arange(len(frame)) >= 4500)
        )
        frame.loc[selected, "label_available_at"] = pd.NaT
    return frame


def safe_score(model, frame, threshold, request):
    if len(frame) < 100 or frame.fraud.nunique() != 2 or frame[FEATURES].isna().any().any():
        return None
    return score(model, frame, threshold, request, 0.05)


def one_stream(name, seed, config, root, method):
    frame = environment(name, seed)
    initial = frame.iloc[:4000]
    initial = initial[initial.label_available_at <= frame.timestamp.iloc[3999]]
    champion = train_model("logistic", initial, seed)
    champion_hash = model_hash(champion)
    frame_hash = dataset_hash(frame)
    # Fixed domain scales are initialized before policy timers, using only initial data.
    template = fingerprint(frame, frame.timestamp.iloc[3999].isoformat(), "logistic")
    scales = {
        key: (
            100.0
            if key.startswith("amount.") or key.startswith("historical_spend.")
            else 500.0
            if key.startswith("account_age_days.")
            else 10.0
            if key.startswith("frequency.") or key.startswith("hour.")
            else 1.0
        )
        for key in template.values
    }
    records = []
    memory_policies = {"memory", "reuse", "no_similarity", "no_negative", "no_cost", "no_quality"}
    reuse_policies = memory_policies - {"memory"}
    for policy_name in config["policies"]:
        policy_root = root / (
            "p-" + hashlib.sha256(f"{name}-{seed}-{method}-{policy_name}".encode()).hexdigest()[:10]
        )
        policy_root.mkdir(parents=True, exist_ok=False)
        store = MemoryStore(policy_root / "memory.sqlite")
        for episode, (historical, fit, cal, threshold_end, comparison_end, later_end) in enumerate(
            [(3999, 6999, 7499, 7999, 8999, 9599), (8999, 11999, 12499, 12999, 13999, 14999)]
        ):

            def at(i):
                return frame.timestamp.iloc[i].isoformat()

            strategies = (
                "none",
                "full_logistic",
                "recent_logistic",
                "incremental_sgd",
                "threshold",
                "sigmoid",
                "alternative_forest",
            )
            if policy_name == "scheduled":
                strategies = ("none", "full_logistic")
            if policy_name in reuse_policies:
                strategies += ("historical_reuse",)
            if policy_name == "frequency":
                previous = store.as_of("stream", at(fit))
                counts = {
                    s: sum(e["metadata"].get("strategy") == s for e in previous)
                    for s in strategies
                    if s != "none"
                }
                strategies = ("none", *sorted(counts, key=lambda s: (-counts[s], s)))
            request = Request(
                champion_id=champion_hash[:16],
                operator="authorized phase6 research",
                authorization_reason="frozen offline simulation protocol",
                trigger_source="experimental",
                experimental_trigger_enabled=True,
                mode="offline_research",
                historical_end=at(historical),
                fit_cutoff=at(fit),
                requested_at=at(fit),
                calibration_cutoff=at(cal),
                threshold_cutoff=at(threshold_end),
                comparison_cutoff=at(comparison_end),
                permitted_strategies=strategies,
                min_total=150,
                min_positive=5,
                min_negative=50,
                label_horizon_hours=3.0,
                min_label_coverage=0.9,
                recent_count=config["recent_count"],
                train_budget=6,
                evaluation_budget=8,
                min_improvement=config["min_improvement"],
                seed=seed,
            )
            later = frame.iloc[comparison_end + 1 : later_end + 1].copy()
            later = later[
                (later.timestamp <= frame.timestamp.iloc[later_end] - pd.Timedelta(hours=3))
                & (later.label_available_at <= later.timestamp + pd.Timedelta(hours=3))
                & (later.label_available_at <= frame.timestamp.iloc[later_end])
                & later.fraud.notna()
            ]
            start = time.perf_counter()
            later_champion = safe_score(champion, later, 0.5, request)
            if policy_name == "static":
                records.append(
                    {
                        "scenario": name,
                        "seed": seed,
                        "method": method,
                        "policy": policy_name,
                        "episode": episode,
                        "status": "champion retained",
                        "later_champion": later_champion,
                        "later_candidate": None,
                        "champion_unchanged": champion_hash == model_hash(champion),
                        "actual_seconds": time.perf_counter() - start,
                        "dataset_sha256": frame_hash,
                    }
                )
                continue
            budget = (
                7
                if policy_name == "full"
                else (1 if policy_name == "scheduled" else config["candidate_budget"])
            )
            retrieval_policy = RetrievalPolicy(
                scales=scales,
                max_distance=config["max_distance"],
                method=method,
                minimum_labels=100,
                min_positive=5,
                cost_weight=0.0 if policy_name == "no_cost" else 0.001,
                use_similarity=policy_name != "no_similarity",
                include_negative=policy_name != "no_negative",
                use_quality_weighting=policy_name != "no_quality",
            )
            _, report, decision = run_memory_research(
                request,
                frame,
                champion,
                "logistic",
                0.5,
                request.comparison_cutoff,
                policy_root,
                store,
                "stream",
                retrieval_policy,
                budget,
                enable_reuse=policy_name in reuse_policies,
                trust_artifacts=True,
                use_memory=policy_name in memory_policies,
                bootstrap_draws=config["draws"],
                record_experiences=policy_name in memory_policies | {"frequency"},
            )
            chosen = report["recommendation"]
            later_candidate = None
            retrospective_candidates = []
            for item in report["candidates"]:
                path, checksum = item.get("artifact_path"), item.get("artifact_sha256")
                if not path or not checksum or "metrics" not in item:
                    continue
                raw = Path(path).read_bytes()
                if hashlib.sha256(raw).hexdigest() != checksum:
                    raise RuntimeError("generated candidate checksum mismatch")
                import io

                model = joblib.load(io.BytesIO(raw))
                observed = safe_score(model, later, item["threshold"], request)
                if observed is None or later_champion is None:
                    continue
                retrospective_candidates.append(
                    {
                        "candidate_id": item["candidate_id"],
                        "strategy": item["strategy"],
                        "metrics": observed,
                        "improvement": observed["average_precision"]
                        - later_champion["average_precision"],
                    }
                )
                if isinstance(chosen, dict) and item["candidate_id"] == chosen["candidate_id"]:
                    later_candidate = observed
                eid = decision.get("memory_experience_ids", {}).get(item["candidate_id"])
                if eid:
                    store.add_outcome(
                        uuid.uuid4().hex,
                        eid,
                        "retrospective",
                        at(later_end),
                        at(later_end),
                        {
                            "champion_metrics": later_champion,
                            "candidate_metrics": observed,
                            "improvement": observed["average_precision"]
                            - later_champion["average_precision"],
                        },
                    )
            records.append(
                {
                    "scenario": name,
                    "seed": seed,
                    "method": method,
                    "policy": policy_name,
                    "episode": episode,
                    "status": report["status"],
                    "recommendation": chosen,
                    "comparison_champion": report.get("champion_metrics"),
                    "candidates": report["candidates"],
                    "decision": decision,
                    "later_champion": later_champion,
                    "later_candidate": later_candidate,
                    "retrospective_candidates": retrospective_candidates,
                    "champion_unchanged": champion_hash == model_hash(champion),
                    "actual_seconds": time.perf_counter() - start,
                    "dataset_sha256": frame_hash,
                }
            )
        store.close()
    return records


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--config", required=True)
    parser.add_argument("--output", required=True)
    parser.add_argument("--resume", help="existing incomplete result directory")
    args = parser.parse_args()
    config_path = Path(args.config)
    config = json.loads(config_path.read_text(encoding="utf-8-sig"))
    paths = sorted(Path("src/darwin").rglob("*.py")) + [
        Path("scripts/phase6_study.py"),
        Path("scripts/phase6_snapshot.py"),
        config_path,
        Path("requirements-lock.txt"),
    ]
    before = hashes(paths)
    if args.resume:
        root = Path(args.resume)
        manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
        if manifest.get("complete") or manifest["source_before"] != before:
            raise RuntimeError(
                "completed run or source/configuration mismatch; preserve and start a new run"
            )
    else:
        root = Path(args.output) / ("p6-" + uuid.uuid4().hex[:12])
        root.mkdir(parents=True, exist_ok=False)
        manifest = {
            "config": config,
            "source_before": before,
            "config_sha256": hashlib.sha256(config_path.read_bytes()).hexdigest(),
            "trigger": "oracle-assisted authorized offline research",
            "complete": False,
        }
        (root / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    checkpoints = root / "checkpoints"
    checkpoints.mkdir(exist_ok=True)
    completed = {}
    for path in sorted(checkpoints.glob("*.json")):
        try:
            saved = json.loads(path.read_text(encoding="utf-8"))
            key = (saved["method"], saved["scenario"], saved["seed"])
            if len(saved["rows"]) == 2 * len(config["policies"]):
                if key in completed:
                    raise RuntimeError("duplicate complete checkpoint")
                completed[key] = saved["rows"]
        except (ValueError, KeyError, OSError):
            # Preserve an incomplete checkpoint; a fresh uniquely named one can be written.
            continue
    design = [(name, seed) for name in config["scenarios"] for seed in config["seeds"]]
    design += [
        (name, seed)
        for name in config.get("supplemental_scenarios", [])
        for seed in config.get("supplemental_seeds", [])
    ]
    for method in config["methods"]:
        for name, seed in design:
            key = (method, name, seed)
            if key in completed:
                print("CHECKPOINT", method, name, seed, flush=True)
                continue
            segment = root / "runs" / ("s-" + uuid.uuid4().hex[:10])
            rows = one_stream(name, seed, config, segment, method)
            checkpoint = {"method": method, "scenario": name, "seed": seed, "rows": rows}
            with (checkpoints / ("checkpoint-" + uuid.uuid4().hex + ".json")).open(
                "x", encoding="utf-8"
            ) as out:
                json.dump(checkpoint, out, default=str, allow_nan=False)
            completed[key] = rows
            print(method, name, seed, len(rows), flush=True)
    results = [row for key in sorted(completed) for row in completed[key]]
    manifest["source_after"] = hashes(paths)
    manifest["lineage_valid"] = manifest["source_before"] == manifest["source_after"]
    if not manifest["lineage_valid"]:
        (root / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
        raise RuntimeError("source or configuration changed")
    result_file = "results-" + uuid.uuid4().hex + ".json"
    summary_file = "summary-" + uuid.uuid4().hex + ".csv"
    with (root / result_file).open("x", encoding="utf-8") as out:
        json.dump(results, out, indent=2, default=str, allow_nan=False)
    with (root / summary_file).open("x", newline="", encoding="utf-8") as out:
        cols = [
            "scenario",
            "seed",
            "method",
            "policy",
            "episode",
            "status",
            "champion_unchanged",
            "actual_seconds",
        ]
        writer = csv.DictWriter(out, fieldnames=cols)
        writer.writeheader()
        writer.writerows([{key: row[key] for key in cols} for row in results])
    manifest.update(complete=True, results_file=result_file, summary_file=summary_file)
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print("RESULT", root, "LINEAGE_VALID", manifest["lineage_valid"], flush=True)


if __name__ == "__main__":
    main()
