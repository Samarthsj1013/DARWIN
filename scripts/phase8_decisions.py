"""Explain preserved adaptation, memory and registry events without modifying them."""

import hashlib
import json
import sqlite3
import time
import uuid
from pathlib import Path

from darwin.explainability.evidence import explain_evidence


def main():
    source_files = [
        Path("scripts/phase8_decisions.py"),
        *Path("src/darwin/explainability").glob("*.py"),
    ]
    source_before = {str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in source_files}
    started = time.perf_counter()
    output = Path("artifacts/outputs") / ("phase8-decisions-" + uuid.uuid4().hex[:12])
    output.mkdir(parents=True, exist_ok=False)
    base = Path("artifacts/outputs/p6-3b5523e1b436")
    results = []
    chosen = set()
    source_hashes = {}
    for path in sorted(base.rglob("report.json")):
        report = json.loads(path.read_text(encoding="utf-8"))
        cutoff = report.get("request", {}).get("comparison_cutoff")
        if not cutoff:
            continue
        if "adaptation" not in chosen:
            request = report["request"]
            evidence = {
                "available_at": cutoff,
                "status": report.get("status"),
                "reason": report.get("reason"),
                "champion_id": request.get("champion_id"),
                "request_id": request.get("request_id"),
                "authorization_reason": request.get("authorization_reason"),
                "train_budget": request.get("train_budget"),
                "evaluation_budget": request.get("evaluation_budget"),
                "recommendation": report.get("recommendation"),
                "mode": request.get("mode"),
                "trigger_source": request.get("trigger_source"),
                "min_total": request.get("min_total"),
                "min_positive": request.get("min_positive"),
                "min_negative": request.get("min_negative"),
                "min_label_coverage": request.get("min_label_coverage"),
                "quality_ok": request.get("quality_ok"),
                "evidence": request.get("evidence"),
                "partitions": report.get("partitions"),
                "candidates": report.get("candidates"),
            }
            results.append(explain_evidence("adaptation", evidence, cutoff).model_dump())
            chosen.add("adaptation")
        for candidate in report.get("candidates", []):
            status = candidate.get("status")
            if status in {"rejected", "recommended for future review"} and status not in chosen:
                result = explain_evidence(
                    "candidate",
                    {**candidate, "available_at": cutoff},
                    cutoff,
                    model_id=candidate.get("candidate_id"),
                )
                results.append(result.model_dump())
                chosen.add(status)
                source_hashes[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
        if {"rejected", "recommended for future review"} <= chosen:
            break
    for path in sorted(base.rglob("memory_decision.json")):
        record = json.loads(path.read_text(encoding="utf-8"))
        if record.get("historical_reuse_attempts"):
            report = json.loads((path.parent / "report.json").read_text(encoding="utf-8"))
            cutoff = report["request"]["requested_at"]
            snapshot = {
                k: record[k]
                for k in ("status", "retrieval", "ranking", "historical_reuse_attempts")
                if k in record
            }
            snapshot["as_of"] = cutoff
            results.append(explain_evidence("memory", snapshot, cutoff).model_dump())
            source_hashes[str(path)] = hashlib.sha256(path.read_bytes()).hexdigest()
            break
    registry_path = Path("artifacts/outputs/phase7-5fa9c87f5be2/registry.sqlite")
    database = sqlite3.connect(registry_path.resolve().as_uri() + "?mode=ro", uri=True)
    for seq, at, event, detail in database.execute(
        "SELECT seq,at,event,detail FROM audit ORDER BY seq"
    ):
        if event not in (
            "registration",
            "validation",
            "approval_requested",
            "approval_decision",
            "promote",
            "rollback",
            "execution_failed",
            "artifact_verification_failed",
            "eligibility_assessed",
        ):
            continue
        data = {"seq": seq, "at": at, "event": event, **json.loads(detail)}
        results.append(explain_evidence("lifecycle", data, at, subject_id=str(seq)).model_dump())
    database.close()
    source_hashes[str(registry_path)] = hashlib.sha256(registry_path.read_bytes()).hexdigest()
    manifest = {
        "records": results,
        "source_sha256": source_hashes,
        "code_before_sha256": source_before,
        "code_after_sha256": {
            str(p): hashlib.sha256(p.read_bytes()).hexdigest() for p in source_files
        },
        "elapsed_seconds": time.perf_counter() - started,
        "limitations": [
            "Existing local simulation records; no operational deployment or causal conclusions."
        ],
    }
    with (output / "manifest.json").open("x", encoding="utf-8") as target:
        json.dump(manifest, target, indent=2, allow_nan=False)
    print(output)


if __name__ == "__main__":
    main()
