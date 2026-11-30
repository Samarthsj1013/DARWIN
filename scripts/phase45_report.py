"""Summarize fixed Phase 4.5 results with stream-level uncertainty."""

import json
import math
from pathlib import Path
from uuid import uuid4

import numpy as np
import pandas as pd


def wilson(hits, n):
    if not n:
        return None
    z = 1.96
    p = hits / n
    den = 1 + z * z / n
    center = (p + z * z / (2 * n)) / den
    half = z * math.sqrt((p * (1 - p) / n) + (z * z / (4 * n * n))) / den
    return [max(0, center - half), min(1, center + half)]


def summarize(root):
    config = json.loads((root / "manifest.json").read_text())["configuration"]
    rows = json.loads((root / "results.json").read_text())
    selected = config.get("selected_strategy", "family")
    station = [r for r in rows if r["scenario"] == "stationary"]
    rng = np.random.default_rng(98421)
    result = {"selected_strategy": selected, "stationary": {}, "scenarios": {}, "acceptance": {}}
    for method in ("original", "single", "family", "persistent", "ks_amount", "adwin_probability"):
        counts = np.array([r["metrics"][method]["incident_count"] for r in station])
        n = len(counts)
        if n:
            rates = [
                float(rng.choice(counts, size=n, replace=True).sum() / (n * 5000) * 1000)
                for _ in range(2000)
            ]
            result["stationary"][method] = {
                "runs": n,
                "false_incidents": int(counts.sum()),
                "per_1000": float(counts.sum() / (n * 5000) * 1000),
                "per_simulated_day": float(counts.sum() / (n * 5000 / 1440)),
                "run_hit_fraction": float((counts > 0).mean()),
                "run_hit_wilson95": wilson(int((counts > 0).sum()), n),
                "rate_bootstrap95": [float(x) for x in np.quantile(rates, [0.025, 0.975])],
                "per_run": counts.tolist(),
                "time_to_first_false_minutes": [
                    int(
                        (
                            pd.Timestamp(
                                row["metrics"][method]["incidents"][0]["first_observation"]
                            )
                            - pd.Timestamp(row["evaluation_start"])
                        ).total_seconds()
                        // 60
                    )
                    if row["metrics"][method].get("incidents")
                    else None
                    for row in station
                ]
                if method in ("original", "single", "family", "persistent")
                else None,
            }
    for name in dict.fromkeys(r["scenario"] for r in rows if r["scenario"] != "stationary"):
        group = [r for r in rows if r["scenario"] == name]
        result["scenarios"][name] = {}
        for method in (
            "original",
            "single",
            "family",
            "persistent",
            "ks_amount",
            "adwin_probability",
        ):
            values = [r["metrics"][method]["strict"] for r in group]
            result["scenarios"][name][method] = {
                "episodes": sum(x["episodes"] for x in values),
                "matched": sum(x["matched"] for x in values),
                "recall_wilson95": wilson(
                    sum(x["matched"] for x in values), sum(x["episodes"] for x in values)
                ),
                "preonset_confirmed": sum(x["preonset_confirmed"] for x in values),
                "missed": sum(x["missed"] for x in values),
                "preonset_overlap": sum(x["overlapping_preonset"] for x in values),
                "late": sum(x["late"] for x in values),
                "duplicates": sum(x["duplicates"] for x in values),
                "unmatched": sum(x["unmatched"] for x in values),
                "delays": [m["delay"] for x in values for m in x["matches"]],
                "delay_from_label": [
                    m["delay_from_first_label"] for x in values for m in x["matches"]
                ],
            }
    false_adapt = sum(
        any(
            d["assessments"][selected]["assessment"] == "adaptation investigation eligible"
            for d in row["decisions"]
        )
        for row in station
    )
    false_concept_original = sum(
        any(
            i.get("diagnosis", {}).get("classification") == "suspected concept drift"
            for i in r["metrics"]["original"]["incidents"]
        )
        for r in station
    )
    result["false_adaptation_runs"] = false_adapt
    result["false_concept_original_runs"] = false_concept_original
    false_concept_revised = sum(
        any(
            "suspected concept drift" in d["assessments"][selected]["tags"]
            for d in row["decisions"]
        )
        for row in station
    )
    result["false_concept_revised_runs"] = false_concept_revised
    if len(station):
        old = result["stationary"]["original"]["per_1000"]
        new = result["stationary"][selected]["per_1000"]
        reduction = (1 - new / old) if old else None
        result["acceptance"]["reduction"] = {
            "value": reduction,
            "target": ">=0.75",
            "passed": reduction is not None and reduction >= 0.75,
        }
        result["acceptance"]["rate"] = {
            "value": new,
            "target": "<=0.08/1000",
            "passed": new <= 0.08,
        }
        for name in ("covariate", "concept"):
            q = result["scenarios"].get(name, {}).get(selected)
            rate = q["matched"] / q["episodes"] if q and q["episodes"] else None
            result["acceptance"][name + "_recall"] = {
                "value": rate,
                "target": ">=0.8",
                "passed": rate is not None and rate >= 0.8,
            }
        result["acceptance"]["false_adaptation"] = {
            "value": false_adapt,
            "target": "0 stationary runs",
            "passed": false_adapt == 0,
        }
        result["acceptance"]["false_concept"] = {
            "baseline_runs": false_concept_original,
            "revised_runs": false_concept_revised,
            "target": "reduce",
            "passed": false_concept_revised < false_concept_original,
        }
    out = root / ("report-" + uuid4().hex)
    out.mkdir()
    (out / "summary.json").write_text(
        json.dumps(result, indent=2, allow_nan=False), encoding="utf-8"
    )
    print("REPORT", out)
    return result


if __name__ == "__main__":
    import sys

    print(json.dumps(summarize(Path(sys.argv[1])), indent=2))
