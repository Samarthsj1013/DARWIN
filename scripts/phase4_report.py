"""Summarize the saved Phase 4 suite; does not rerun or change detector settings."""

import csv
import json
from pathlib import Path
from uuid import uuid4

from darwin.drift_benchmark import episodes, match_episodes, timestamp_to_index


def summarize(root):
    rows = json.loads((root / "index.json").read_text(encoding="utf-8"))
    output = []
    methods = {
        "psi_amount": ("psi", "amount"),
        "wasserstein_amount": ("wasserstein", "amount"),
        "js_amount": ("js", "amount"),
        "chi_square_channel": ("chi_square", "channel"),
        "page_hinkley_probability": ("page_hinkley", "probability"),
        "ddm_error": ("ddm", "error"),
        "adwin_brier": ("adwin", "brier"),
    }
    for row in rows:
        run = Path(row["path"])
        data = row["result"]
        oracle = json.loads((run / "ground_truth_evaluation_only.json").read_text(encoding="utf-8"))
        observations = json.loads((run / "observations.json").read_text(encoding="utf-8"))
        results = dict(data["benchmarks"])
        for name, (detector, signal) in methods.items():
            times = sorted(
                {
                    timestamp_to_index(e["timestamp"], oracle["evaluation_start"])
                    for e in observations
                    if e["detector"] == detector
                    and e["signal"] == signal
                    and e["state"] == "detection"
                }
            )
            results[name] = match_episodes(
                episodes(oracle), times, data["observed"] - 1, horizon=1000
            )
        decisions = json.loads((run / "diagnostics.json").read_text(encoding="utf-8"))
        by_index = {timestamp_to_index(d["time"], oracle["evaluation_start"]): d for d in decisions}
        incident_rows = json.loads((run / "incidents.json").read_text(encoding="utf-8"))
        first_by_confirmation = {
            timestamp_to_index(i["confirmed_at"], oracle["evaluation_start"]): timestamp_to_index(
                i["first_observation"], oracle["evaluation_start"]
            )
            for i in incident_rows
        }
        matched = []
        expected = data["diagnoses"][0]["expected_illustrative"] if data["diagnoses"] else None
        for match in results["aggregate"]["matches"]:
            if match["alarm"] is not None and match["alarm"] in by_index:
                observed = by_index[match["alarm"]]["diagnosis"]["classification"]
                matched.append(
                    {
                        "onset": match["onset"],
                        "alarm": match["alarm"],
                        "diagnosis_at_confirmation": observed,
                        "illustrative_expected": expected,
                        "matches_expected": observed == expected,
                        "first_observation_index": first_by_confirmation.get(match["alarm"]),
                        "evidence_started_before_onset": first_by_confirmation.get(
                            match["alarm"], match["alarm"]
                        )
                        < match["onset"],
                    }
                )
        output.append(
            {
                "scenario": row["scenario"],
                "seed": row["seed"],
                "received": data["received"],
                "observed": data["observed"],
                "insufficient_fraction": data["insufficient_fraction"],
                "runtime_seconds": data["runtime_seconds"],
                "detector_execution_seconds": data.get("detector_execution_seconds"),
                "diagnoses": data["diagnoses"],
                "matched_diagnoses": matched,
                "benchmarks": results,
            }
        )
    export_dir = root / ("comparison-" + uuid4().hex)
    export_dir.mkdir(exist_ok=False)
    (export_dir / "comparison.json").write_text(
        json.dumps(output, indent=2, allow_nan=False), encoding="utf-8"
    )
    with (export_dir / "comparison.csv").open("x", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(
            stream,
            fieldnames=[
                "scenario",
                "seed",
                "method",
                "episodes",
                "detected",
                "missed",
                "unmatched_alerts",
                "duplicates",
                "precision",
                "recall",
                "f1",
                "false_per_1000",
                "delays_transactions",
            ],
        )
        writer.writeheader()
        for row in output:
            for method, result in row["benchmarks"].items():
                writer.writerow(
                    {
                        "scenario": row["scenario"],
                        "seed": row["seed"],
                        "method": method,
                        "episodes": result["episodes"],
                        "detected": result["detected"],
                        "missed": result["missed"],
                        "unmatched_alerts": result["false_alarms"],
                        "duplicates": result["duplicates"],
                        "precision": result["precision"],
                        "recall": result["recall"],
                        "f1": result["f1"],
                        "false_per_1000": result["false_per_1000"],
                        "delays_transactions": str(
                            [m["delay_transactions"] for m in result["matches"]]
                        ),
                    }
                )
    print(f"exported {export_dir}")
    return output


if __name__ == "__main__":
    import sys

    print(f"summarized {len(summarize(Path(sys.argv[1])))} runs")
