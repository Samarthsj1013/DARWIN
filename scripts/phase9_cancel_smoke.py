"""Start and explicitly cancel one bounded synthetic replay."""

import time

import httpx

from darwin.application.evidence import reference

BASE = "http://127.0.0.1:8765/api/v1"
before = reference()["sha256"]
with httpx.Client(timeout=30) as client:
    response = client.post(
        f"{BASE}/replays", json={"authorized": True, "seed": 405, "transactions": 500}
    )
    response.raise_for_status()
    job = response.json()["job_id"]
    time.sleep(1)
    denied = client.post(
        f"{BASE}/jobs/{job}/cancel", json={"authorized": False, "operator": "verification"}
    )
    stopped = client.post(
        f"{BASE}/jobs/{job}/cancel", json={"authorized": True, "operator": "verification"}
    )
    stopped.raise_for_status()
    final = client.get(f"{BASE}/jobs/{job}").json()
    unchanged = before == reference()["sha256"]
    print(f"Job {job}: denied={denied.status_code}; final={final['state']}; reference={unchanged}")
    if denied.status_code != 403 or final["state"] != "cancelled" or not unchanged:
        raise SystemExit(1)
