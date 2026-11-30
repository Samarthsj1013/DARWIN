"""Reconstruct the eight historical stationary incidents from preserved Phase 4 artifacts."""

import json
from pathlib import Path
from uuid import uuid4


def audit(root, output):
    rows = json.loads((root / "index.json").read_text(encoding="utf-8"))
    records = []
    for row in rows:
        if row["scenario"] != "stationary":
            continue
        run = Path(row["path"])
        incidents = json.loads((run / "incidents.json").read_text(encoding="utf-8"))
        decisions = json.loads((run / "diagnostics.json").read_text(encoding="utf-8"))
        monitoring = json.loads((run / "monitoring.json").read_text(encoding="utf-8"))
        for incident in incidents:
            selected = [
                d
                for d in decisions
                if incident["first_observation"] <= d["time"] <= incident["confirmed_at"]
            ]
            history = []
            for snapshot in selected:
                window = next(
                    (x for x in monitoring if x["evaluation_time"] == snapshot["time"]), None
                )
                history.append(
                    {
                        "label_counts": {
                            "total": window["arrival_cohort"]["n"],
                            "positive": window["arrival_cohort"]["positive"],
                            "negative": window["arrival_cohort"]["n"]
                            - window["arrival_cohort"]["positive"],
                        }
                        if window
                        else None,
                        "time": snapshot["time"],
                        "diagnosis": snapshot["diagnosis"],
                        "detections": [
                            x
                            for x in snapshot["evidence"]
                            if x["state"] in ("detection", "warning")
                        ],
                        "available_label_cohort": window["arrival_cohort"] if window else None,
                        "event_cohort": window["event_cohort"] if window else None,
                    }
                )
            records.append(
                {
                    "seed": row["seed"],
                    "run": str(run),
                    "id": incident["id"],
                    "first_observation": incident["first_observation"],
                    "confirmed_at": incident["confirmed_at"],
                    "resolved_at": incident.get("resolved_at"),
                    "final_state": incident["state"],
                    "final_diagnosis": incident.get("diagnosis"),
                    "reference_configuration": row["result"]["config"]["detectors"],
                    "confirmation_history": history,
                    "limitations": [
                        "cohort totals are snapshot-level, not necessarily detector-specific",
                        "causation cannot be inferred from saved evidence",
                    ],
                }
            )
    output.mkdir(parents=True, exist_ok=False)
    (output / "false_incidents.json").write_text(
        json.dumps(records, indent=2, allow_nan=False), encoding="utf-8"
    )
    print(f"audited {len(records)} incidents: {output}")
    return records


if __name__ == "__main__":
    audit(
        Path("artifacts/outputs/phase4-suite-6a226642eb834b7c9cf699abc4a3b40c"),
        Path("artifacts/outputs") / ("phase45-audit-" + uuid4().hex),
    )
