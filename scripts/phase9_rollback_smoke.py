"""Exercise a second approved simulation promotion and rollback to the first."""

import httpx

from darwin.application.evidence import reference

BASE = "http://127.0.0.1:8765/api/v1/registry/simulation"
JOB = "26172e384abf4e7291bac2ae6d88110d"
NEXT = "3f8d985fa65d483a88d5f1fab76565c3"
FIRST = "cf9afcb3247f410b85d8e0b43a3a83b3"
AUTH = {"authorized": True, "operator": "Phase 9 verification"}
before = reference()["sha256"]
with httpx.Client(timeout=30) as client:
    response = client.post(f"{BASE}/import", json={**AUTH, "job_id": JOB, "candidate_id": NEXT})
    response.raise_for_status()
    for action, target in (("promote", NEXT), ("rollback", FIRST)):
        response = client.post(
            f"{BASE}/requests",
            json={**AUTH, "action": action, "target": target, "reason": "isolated demonstration"},
        )
        response.raise_for_status()
        rid = response.json()["request_id"]
        response = client.post(f"{BASE}/requests/{rid}/decision", json={**AUTH, "approve": True})
        response.raise_for_status()
        response = client.post(f"{BASE}/requests/{rid}/execute", json=AUTH)
        response.raise_for_status()
        print(f"{action}: request {rid}, simulated active {response.json()['active']}")
    unchanged = before == reference()["sha256"]
    print(f"Reference unchanged: {unchanged}")
    if not unchanged:
        raise SystemExit(1)
