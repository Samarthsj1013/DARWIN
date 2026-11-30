"""Run a single explicitly authorized Phase 9 synthetic replay through the API."""

import time

from fastapi.testclient import TestClient

from darwin.application.api import app
from darwin.application.evidence import reference

before = reference()["sha256"]
with TestClient(app) as client:
    response = client.post(
        "/api/v1/replays", json={"authorized": True, "seed": 201, "transactions": 500}
    )
    response.raise_for_status()
    job_id = response.json()["job_id"]
    print(f"Job: {job_id}", flush=True)
    while True:
        job = client.get(f"/api/v1/jobs/{job_id}").json()
        if job["state"] not in {"queued", "running"}:
            break
        time.sleep(2)
    print(f"State: {job['state']}; result: {job['result']}; error: {job['error']}", flush=True)
    if job["state"] != "completed":
        raise SystemExit(1)
    monitoring = client.get(f"/api/v1/jobs/{job_id}/monitoring")
    monitoring.raise_for_status()
    print(f"Online monitoring: {monitoring.json()}", flush=True)
after = reference()["sha256"]
print(f"Reference checksum unchanged: {before == after}", flush=True)
if before != after:
    raise SystemExit(1)
