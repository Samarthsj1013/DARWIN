"""Allowlisted access to preserved research evidence, never arbitrary local paths."""

import hashlib
import json
import sqlite3
from contextlib import closing
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUTPUT = ROOT / "artifacts" / "outputs"
BASELINE_ID = "7abf4222830c48d0afa8f148c07977cc"
REFERENCE_HASH = "bfc17805ab5560b670e32cd79358c7b13381fa8a2ee57ad49b3a3888a41a66b2"
PHASE8_ID = "phase8-63c0af384929"


def read_json(path: Path) -> dict:
    if not path.is_file():
        raise FileNotFoundError("Research artifact unavailable")
    value = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(value, dict):
        raise ValueError("Unsupported research artifact")
    return value


def reference() -> dict:
    path = OUTPUT / BASELINE_ID / "logistic.joblib"
    report = read_json(OUTPUT / BASELINE_ID / "report.json")
    checksum = hashlib.sha256(path.read_bytes()).hexdigest() if path.is_file() else None
    return {
        "designation_version": 1,
        "model_id": "phase2-seed42-logistic",
        "source_experiment": BASELINE_ID,
        "dataset_kind": report.get("dataset_kind"),
        "dataset_sha256": report.get("dataset_sha256_canonical_csv"),
        "features": report.get("features"),
        "training_cutoff": report.get("cutoffs", {}).get("train"),
        "preprocessing": "fitted ColumnTransformer and logistic regression pipeline",
        "compatibility_note": (
            "The trusted artifact was inspected locally: fitted feature order matched the source "
            "report. Full dtype compatibility is not established."
        ),
        "sha256": checksum,
        "expected_sha256": REFERENCE_HASH,
        "integrity_verified": checksum == REFERENCE_HASH,
        "designation": "research reference; not a production champion",
    }


def explanations() -> list[dict]:
    manifest = read_json(OUTPUT / PHASE8_ID / "manifest.json")
    reports = manifest.get("reports")
    if not isinstance(reports, dict):
        raise ValueError("Unsupported explanation manifest")
    return [
        {"family": family, "record": result.get("record")}
        for family, result in reports.items()
        if isinstance(result, dict)
    ]


def global_explanation() -> dict:
    manifest = read_json(OUTPUT / PHASE8_ID / "manifest.json")
    result = manifest.get("global")
    if not isinstance(result, dict):
        raise ValueError("Unsupported global explanation")
    return result


def memory_analysis() -> dict:
    analysis = read_json(OUTPUT / "phase6-final-analysis.json")
    if not isinstance(analysis.get("policies"), dict) or not isinstance(
        analysis.get("core_paired"), dict
    ):
        raise ValueError("Unsupported memory analysis")
    return analysis


def drift_scenarios() -> dict:
    manifest = read_json(OUTPUT / PHASE8_ID / "manifest.json")
    scenarios = manifest.get("scenarios")
    if not isinstance(scenarios, dict):
        raise ValueError("Unsupported scenario evidence")
    return scenarios


def historical_registry() -> dict:
    path = OUTPUT / "phase7-5fa9c87f5be2" / "registry.sqlite"
    if not path.is_file():
        raise FileNotFoundError("Historical registry unavailable")
    with closing(sqlite3.connect(path.as_uri() + "?mode=ro", uri=True)) as db:
        models = [
            {"id": row[0], "parent": row[1], "metadata": json.loads(row[2])}
            for row in db.execute("SELECT id,parent,metadata FROM models ORDER BY id")
        ]
        row = db.execute("SELECT active FROM pointer WHERE singleton=1").fetchone()
    return {"models": models, "historical_simulated_active": row[0] if row else None}


def experiment_catalog() -> list[dict]:
    sources = (
        (BASELINE_ID, "baseline", "report.json"),
        ("phase46-final-a83f237b960140fda48d456b6dcccae8", "detector", "manifest.json"),
        ("p6-4409c5991c8b", "memory", "manifest.json"),
        ("phase7-5fa9c87f5be2", "registry simulation", "manifest.json"),
        (PHASE8_ID, "explainability", "manifest.json"),
    )
    result = []
    for identifier, kind, filename in sources:
        path = OUTPUT / identifier / filename
        entry = {"id": identifier, "kind": kind, "available": path.is_file()}
        if path.is_file():
            try:
                read_json(path)
                entry["sha256"] = hashlib.sha256(path.read_bytes()).hexdigest()
                entry["validation"] = "JSON object; detailed schema compatibility not established"
            except (OSError, ValueError):
                entry["validation"] = "invalid or unreadable"
        result.append(entry)
    return result


def decisions() -> list[dict]:
    manifest = read_json(OUTPUT / "phase8-decisions-baaba3374718" / "manifest.json")
    records = manifest.get("records")
    if not isinstance(records, list):
        raise ValueError("Unsupported decision manifest")
    return [record for record in records if isinstance(record, dict)]
