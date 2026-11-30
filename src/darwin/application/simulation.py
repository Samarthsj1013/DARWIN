"""Isolated Phase 7 simulation wrapper; no reference-model writes."""

import re

from darwin.application.evidence import OUTPUT, ROOT, read_json
from darwin.registry.integration import register_candidate
from darwin.registry.store import Registry

DATABASE = ROOT / "artifacts" / "phase9" / "registry.sqlite"


def registry():
    DATABASE.parent.mkdir(parents=True, exist_ok=True)
    return Registry(DATABASE, OUTPUT)


def import_candidate(job, candidate_id):
    run = job["result"]
    if job["state"] != "completed" or not run or not re.fullmatch(r"adaptation-[0-9a-f]{32}", run):
        raise ValueError("Completed adaptation required")
    report = read_json(OUTPUT / run / "report.json")
    reg = registry()
    try:
        return register_candidate(reg, report, candidate_id)
    finally:
        reg.close()


def overview():
    reg = registry()
    try:
        rows = reg.db.execute("SELECT id,parent,created FROM models ORDER BY created,id").fetchall()
        audit = reg.db.execute(
            "SELECT seq,at,event FROM audit ORDER BY seq DESC LIMIT 100"
        ).fetchall()
        requests = reg.db.execute(
            "SELECT id,action,target,operator,reason,decision,created,decided,executed "
            "FROM requests ORDER BY created DESC LIMIT 100"
        ).fetchall()
        return {
            "models": [dict(row) for row in rows],
            "active": reg.active(),
            "generation": reg.generation(),
            "audit": [dict(row) for row in audit],
            "requests": [dict(row) for row in requests],
        }
    finally:
        reg.close()


def request(action, target, operator, reason):
    reg = registry()
    try:
        metadata = reg.model(target)["metadata"]
        policy = {
            "expected_" + key: metadata[key]
            for key in ("feature_schema", "preprocessing", "calibration")
        }
        return reg.request(action, target, operator, reason, policy)
    finally:
        reg.close()


def decide(request_id, operator, approve):
    reg = registry()
    try:
        reg.decide(request_id, operator, approve)
    finally:
        reg.close()


def execute(request_id, operator):
    reg = registry()
    try:
        reg.execute(request_id, operator)
        return reg.active()
    finally:
        reg.close()
