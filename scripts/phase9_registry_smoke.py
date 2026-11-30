"""Explicitly exercise one isolated simulated transition against a completed job."""

import httpx

from darwin.application.evidence import reference

BASE = "http://127.0.0.1:8765/api/v1/registry/simulation"
JOB = "274c7446a908466795f0832b2a5dedae"
MODEL = "cf9afcb3247f410b85d8e0b43a3a83b3"
AUTH = {"authorized": True, "operator": "Phase 9 verification"}
before = reference()["sha256"]
with httpx.Client(timeout=30) as client:
    imported = client.post(f"{BASE}/import", json={**AUTH, "job_id": JOB, "candidate_id": MODEL})
    imported.raise_for_status()
    requested = client.post(
        f"{BASE}/requests",
        json={**AUTH, "action": "promote", "target": MODEL, "reason": "isolated demonstration"},
    )
    requested.raise_for_status()
    rid = requested.json()["request_id"]
    approved = client.post(f"{BASE}/requests/{rid}/decision", json={**AUTH, "approve": True})
    approved.raise_for_status()
    executed = client.post(f"{BASE}/requests/{rid}/execute", json=AUTH)
    executed.raise_for_status()
    duplicate = client.post(f"{BASE}/requests/{rid}/execute", json=AUTH)
    after = reference()["sha256"]
    print(f"Request {rid}; simulated active: {executed.json()['active']}")
    print(f"Duplicate status: {duplicate.status_code}; reference unchanged: {before == after}")
    if duplicate.status_code != 409 or before != after:
        raise SystemExit(1)
