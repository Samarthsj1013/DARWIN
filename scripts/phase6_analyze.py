"""Recompute descriptive summaries for completed Phase 6 study outputs."""

import argparse
import hashlib
import json
import statistics
from collections import Counter, defaultdict
from pathlib import Path

import numpy as np


def chosen_metrics(row):
    return (
        row.get("later_candidate")
        if isinstance(row.get("recommendation"), dict)
        else row.get("later_champion")
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run")
    parser.add_argument("--output", required=True)
    args = parser.parse_args()
    root = Path(args.run)
    manifest = json.loads((root / "manifest.json").read_text(encoding="utf-8"))
    if not manifest.get("complete") or not manifest.get("lineage_valid"):
        raise ValueError("completed, fingerprint-verified study required")
    source = root / manifest["results_file"]
    raw = source.read_bytes()
    rows = json.loads(raw)
    if not rows:
        raise ValueError("empty study")
    output = {
        "result_sha256": hashlib.sha256(raw).hexdigest(),
        "rows": len(rows),
        "champions_changed": sum(not row["champion_unchanged"] for row in rows),
        "policies": {},
        "scenarios": {},
    }
    for policy in sorted({row["policy"] for row in rows}):
        group = [row for row in rows if row["policy"] == policy]
        recommendations = [row for row in group if isinstance(row.get("recommendation"), dict)]
        known = [
            row
            for row in recommendations
            if row.get("later_candidate") and row.get("later_champion")
        ]
        metrics = [chosen_metrics(row) for row in group]
        output["policies"][policy] = {
            "episodes": len(group),
            "statuses": dict(Counter(row["status"] for row in group)),
            "recommendations": len(recommendations),
            "known_later_recommendations": len(known),
            "harmful_recommendations": sum(
                row["later_candidate"]["average_precision"]
                < row["later_champion"]["average_precision"]
                for row in known
            ),
            "mean_later_ap": statistics.mean(
                x["average_precision"]
                for x in metrics
                if x and x.get("average_precision") is not None
            )
            if any(x and x.get("average_precision") is not None for x in metrics)
            else None,
            "mean_episode_seconds": statistics.mean(row["actual_seconds"] for row in group),
            "candidate_evaluations": sum(
                sum("metrics" in c for c in row.get("candidates", [])) for row in group
            ),
            "retrieval_episodes": sum(
                bool(row.get("decision", {}).get("retrieval", {}).get("accepted")) for row in group
            ),
            "fallbacks": sum(
                row.get("decision", {}).get("status") == "memory-free fallback" for row in group
            ),
            "historical_loads": sum(
                item["status"] == "loaded"
                for row in group
                for item in row.get("decision", {}).get("historical_reuse_attempts", [])
            ),
        }
    for scenario in sorted({row["scenario"] for row in rows}):
        output["scenarios"][scenario] = {}
        for policy in sorted({row["policy"] for row in rows}):
            group = [row for row in rows if row["scenario"] == scenario and row["policy"] == policy]
            if not group:
                continue
            metrics = [chosen_metrics(row) for row in group]
            ap = [
                x["average_precision"]
                for x in metrics
                if x and x.get("average_precision") is not None
            ]
            output["scenarios"][scenario][policy] = {
                "episodes": len(group),
                "mean_later_ap": statistics.mean(ap) if ap else None,
                "known_later": len(ap),
                "recommendations": sum(
                    isinstance(row.get("recommendation"), dict) for row in group
                ),
                "statuses": dict(Counter(row["status"] for row in group)),
            }
    index = {(r["scenario"], r["seed"], r["episode"], r["policy"]): r for r in rows}
    groups = defaultdict(list)
    ap_gaps = defaultdict(list)
    for scenario, seed, episode, policy in index:
        if scenario not in {"recurring_concept", "recurring_covariate"} or policy != "budget":
            continue
        other = index.get((scenario, seed, episode, "reuse"))
        if not other:
            continue
        budget = index[(scenario, seed, episode, policy)]
        groups[seed].append(budget["actual_seconds"] - other["actual_seconds"])
        a, b = chosen_metrics(budget), chosen_metrics(other)
        if a and b:
            ap_gaps[seed].append(b["average_precision"] - a["average_precision"])
    if groups:
        values = np.array([statistics.mean(groups[seed]) for seed in sorted(groups)])
        rng = np.random.default_rng(6306)
        draws = rng.choice(values, size=(10000, len(values)), replace=True).mean(axis=1)
        output["core_paired"] = {
            "seed_count": len(values),
            "cost_budget_minus_reuse_by_seed": values.tolist(),
            "mean_cost_difference": float(values.mean()),
            "cost_percentile_95": np.quantile(draws, [0.025, 0.975]).tolist(),
            "mean_later_ap_difference": statistics.mean(
                statistics.mean(ap_gaps[seed]) for seed in sorted(ap_gaps)
            )
            if ap_gaps
            else None,
            "bootstrap_seed": 6306,
            "bootstrap_draws": 10000,
        }
    with Path(args.output).open("x", encoding="utf-8") as out:
        json.dump(output, out, indent=2, allow_nan=False)
    print(args.output)


if __name__ == "__main__":
    main()
