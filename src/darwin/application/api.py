"""Local research evidence and explicitly authorized replay API."""

import csv
import json
import re
import sqlite3
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Literal

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel, Field

from darwin.application import evidence, jobs, memory, simulation


@asynccontextmanager
async def lifespan(_app):
    jobs.initialize()
    yield


app = FastAPI(title="DARWIN research API", version="0.1.0", lifespan=lifespan)
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:5173", "http://localhost:5173"],
    allow_methods=["GET", "POST"],
    allow_headers=["Content-Type"],
)

LIMITATIONS = [
    "Phase 4.6 concept drift reliability acceptance failed.",
    "Phase 6 effectiveness is mixed or inconclusive (classification B).",
    "Phase 8 suspected covariate shift even for the stationary control.",
    "Synthetic research only; no real-world fraud validation or production champion.",
    "Attributions are not causal; SHAP is not integrated.",
    "Lifecycle operations are research simulations; local operator names are not authentication.",
]


class ReplayRequest(BaseModel):
    seed: int = Field(default=201, ge=0, le=1000000)
    transactions: int = Field(default=500, ge=100, le=2000)
    scenario: Literal["stationary", "covariate", "concept", "recurring"] = "stationary"
    authorized: bool = False


class AdaptationRequest(BaseModel):
    seed: int = Field(default=401, ge=0, le=1000000)
    operator: str = Field(min_length=1, max_length=100, pattern=r"\S")
    reason: str = Field(min_length=1, max_length=300, pattern=r"\S")
    authorized: bool = False
    strategy: Literal["full", "recent", "threshold", "sigmoid", "incremental_sgd"] = "full"
    train_budget: int = Field(default=1, ge=0, le=3)
    evaluation_budget: int = Field(default=2, ge=1, le=4)


class Authorization(BaseModel):
    operator: str = Field(min_length=1, max_length=100, pattern=r"\S")
    authorized: bool = False


class CandidateImport(Authorization):
    job_id: str = Field(pattern=r"^[0-9a-f]{32}$")
    candidate_id: str = Field(pattern=r"^[0-9a-f]{32}$")


class TransitionRequest(Authorization):
    action: Literal["promote", "rollback"]
    target: str = Field(pattern=r"^[0-9a-f]{32}$")
    reason: str = Field(min_length=1, max_length=300, pattern=r"\S")


class TransitionDecision(Authorization):
    approve: bool


def authorize(request: Authorization):
    if not request.authorized:
        raise HTTPException(status_code=403, detail="Explicit research authorization required")


@app.get("/api/v1/registry/simulation")
def simulation_overview():
    return {"scope": "isolated simulation", **safe_read(simulation.overview)}


@app.post("/api/v1/registry/simulation/import")
def simulation_import(request: CandidateImport):
    authorize(request)
    job = jobs.get(request.job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    try:
        return {"model_id": simulation.import_candidate(job, request.candidate_id)}
    except (OSError, ValueError, KeyError, sqlite3.Error):
        raise HTTPException(status_code=409, detail="Candidate cannot be imported") from None


@app.post("/api/v1/registry/simulation/requests")
def simulation_request(request: TransitionRequest):
    authorize(request)
    try:
        return {
            "request_id": simulation.request(
                request.action, request.target, request.operator, request.reason
            )
        }
    except (OSError, ValueError, KeyError, sqlite3.Error):
        raise HTTPException(status_code=409, detail="Simulation request rejected") from None


@app.post("/api/v1/registry/simulation/requests/{request_id}/decision")
def simulation_decision(request_id: str, request: TransitionDecision):
    authorize(request)
    try:
        simulation.decide(request_id, request.operator, request.approve)
        return {"decision": "approved" if request.approve else "rejected"}
    except (OSError, ValueError, KeyError, sqlite3.Error):
        raise HTTPException(status_code=409, detail="Simulation decision rejected") from None


@app.post("/api/v1/registry/simulation/requests/{request_id}/execute")
def simulation_execute(request_id: str, request: Authorization):
    authorize(request)
    try:
        return {"active": simulation.execute(request_id, request.operator)}
    except (OSError, ValueError, KeyError, sqlite3.Error):
        raise HTTPException(status_code=409, detail="Simulation execution rejected") from None


@app.post("/api/v1/replays", status_code=202)
def create_replay(request: ReplayRequest):
    if not request.authorized:
        raise HTTPException(status_code=403, detail="Explicit research authorization required")
    try:
        return {"job_id": jobs.start(request.model_dump())}
    except RuntimeError:
        raise HTTPException(status_code=409, detail="A replay is already running") from None


@app.post("/api/v1/adaptations", status_code=202)
def create_adaptation(request: AdaptationRequest):
    if not request.authorized:
        raise HTTPException(status_code=403, detail="Explicit research authorization required")
    try:
        return {"job_id": jobs.start({**request.model_dump(), "kind": "adaptation"})}
    except RuntimeError:
        raise HTTPException(status_code=409, detail="A research job is already running") from None


@app.get("/api/v1/jobs")
def list_jobs():
    return {"items": jobs.list_jobs()}


@app.get("/api/v1/jobs/{job_id}")
def get_job(job_id: str):
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    return job


@app.post("/api/v1/jobs/{job_id}/cancel")
def cancel_job(job_id: str, request: Authorization):
    authorize(request)
    try:
        jobs.cancel(job_id)
        return {"state": "cancelled"}
    except (RuntimeError, ValueError):
        raise HTTPException(status_code=409, detail="Job cannot be cancelled") from None


def replay_run(job_id: str):
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    run_id = job["result"]
    if (
        job["state"] != "completed"
        or not run_id
        or not re.fullmatch(r"phase3-[0-9a-f]{32}", run_id)
    ):
        raise HTTPException(status_code=409, detail="Completed replay required")
    return run_id


@app.get("/api/v1/jobs/{job_id}/monitoring")
def job_monitoring(job_id: str):
    run_id = replay_run(job_id)
    summary = safe_read(lambda: evidence.read_json(evidence.OUTPUT / run_id / "summary.json"))
    return {
        "source_experiment": run_id,
        "scenario": summary.get("scenario"),
        "seed": summary.get("seed"),
        "observed": summary.get("observed"),
        "labels_received": summary.get("labels_received"),
        "online_final": summary.get("online_final"),
        "runtime_seconds": summary.get("runtime_seconds"),
    }


@app.get("/api/v1/jobs/{job_id}/predictions")
def job_predictions(
    job_id: str, offset: int = Query(0, ge=0), limit: int = Query(25, ge=1, le=100)
):
    run_id = replay_run(job_id)
    try:
        with (evidence.OUTPUT / run_id / "predictions.csv").open(
            encoding="utf-8", newline=""
        ) as stream:
            rows = list(csv.DictReader(stream))
    except (OSError, csv.Error):
        raise HTTPException(status_code=503, detail="Replay predictions unavailable") from None
    keys = (
        "transaction_id",
        "event_time",
        "prediction_time",
        "model_id",
        "model_version",
        "probability",
        "threshold",
        "predicted_class",
        "latency_seconds",
    )
    if rows and not set(keys).issubset(rows[0]):
        raise HTTPException(status_code=503, detail="Replay predictions invalid")
    return {
        "source_experiment": run_id,
        "offset": offset,
        "total": len(rows),
        "items": [{key: row[key] for key in keys} for row in rows[offset : offset + limit]],
    }


@app.get("/api/v1/jobs/{job_id}/timeline")
def job_timeline(job_id: str):
    run_id = replay_run(job_id)
    try:
        with (evidence.OUTPUT / run_id / "monitoring.csv").open(
            encoding="utf-8", newline=""
        ) as stream:
            rows = list(csv.DictReader(stream))
    except (OSError, csv.Error):
        raise HTTPException(status_code=503, detail="Replay timeline unavailable") from None
    return {"source_experiment": run_id, "items": rows[:100]}


@app.get("/api/v1/jobs/{job_id}/adaptation")
def job_adaptation(job_id: str):
    job = jobs.get(job_id)
    if not job:
        raise HTTPException(status_code=404, detail="Job not found")
    run_id = job["result"]
    if (
        job["state"] != "completed"
        or not run_id
        or not re.fullmatch(r"adaptation-[0-9a-f]{32}", run_id)
    ):
        raise HTTPException(status_code=409, detail="Completed adaptation required")
    report = safe_read(lambda: evidence.read_json(evidence.OUTPUT / run_id / "report.json"))
    keys = (
        "candidate_id",
        "strategy",
        "family",
        "status",
        "reason",
        "primary_improvement",
        "training_seconds",
        "evaluation_seconds",
        "metrics",
    )
    candidates = [{key: row.get(key) for key in keys} for row in report.get("candidates", [])]
    recommendation = report.get("recommendation")
    if isinstance(recommendation, dict):
        recommendation = {key: recommendation.get(key) for key in ("candidate_id", "strategy")}
    return {
        "source_experiment": run_id,
        "status": report.get("status"),
        "reason": report.get("reason"),
        "recommendation": recommendation,
        "champion_metrics": report.get("champion_metrics"),
        "comparison_evidence": report.get("partitions", {}).get("comparison"),
        "candidates": candidates,
        "lifecycle": report.get("lifecycle"),
        "interpretation": "offline synthetic research; recommendation does not promote",
    }


def safe_read(reader):
    try:
        return reader()
    except (OSError, ValueError, KeyError, json.JSONDecodeError, sqlite3.Error):
        raise HTTPException(
            status_code=503, detail="Research evidence unavailable or invalid"
        ) from None


@app.get("/api/v1/health")
def health():
    return {"status": "ok", "scope": "local research"}


@app.get("/api/v1/readiness")
def readiness():
    ref = safe_read(evidence.reference)
    return {
        "ready": ref["integrity_verified"],
        "reference_integrity": ref["integrity_verified"],
        "scope": "reference artifact only; Phase 9 application acceptance is incomplete",
    }


@app.get("/api/v1/overview")
def overview():
    registry = safe_read(simulation.overview)
    return {
        "reference": safe_read(evidence.reference),
        "limitations": LIMITATIONS,
        "active_model": registry["active"],
        "active_model_status": "isolated local simulation pointer",
        "application_status": "Phase 9 integration in progress",
    }


@app.get("/api/v1/experiments")
def experiments():
    return {"items": evidence.experiment_catalog(), "scope": "allowlisted historical artifacts"}


@app.get("/api/v1/explanations")
def explanations():
    return {
        "source_experiment": evidence.PHASE8_ID,
        "items": safe_read(evidence.explanations),
        "global": safe_read(evidence.global_explanation),
    }


@app.get("/api/v1/memory/analysis")
def memory_analysis():
    return {
        "source_experiment": "p6-4409c5991c8b",
        "interpretation": "retrospective synthetic research; not a current decision input",
        "classification": "B: research effectiveness mixed or inconclusive",
        "analysis": safe_read(evidence.memory_analysis),
    }


@app.get("/api/v1/memory/experiences")
def memory_experiences(cutoff: datetime):
    if cutoff.tzinfo is None or cutoff.utcoffset() is None:
        raise HTTPException(status_code=422, detail="Timezone-aware cutoff required")
    return {
        "source_experiment": "p6-4409c5991c8b",
        "scope": "single preserved synthetic stream; strict as-of cutoff",
        "cutoff": cutoff.isoformat(),
        "items": safe_read(lambda: memory.experiences(cutoff.isoformat())),
    }


@app.get("/api/v1/drift/scenarios")
def drift_scenarios():
    return {
        "source_experiment": evidence.PHASE8_ID,
        "interpretation": (
            "synthetic historical observations; diagnosis is not confirmed concept drift"
        ),
        "scenarios": safe_read(evidence.drift_scenarios),
    }


@app.get("/api/v1/registry/historical")
def historical_registry():
    return {
        "source_experiment": "phase7-5fa9c87f5be2",
        "interpretation": (
            "historical isolated lifecycle fixture; not the current application pointer"
        ),
        "registry": safe_read(evidence.historical_registry),
    }


@app.get("/api/v1/decisions")
def decisions(offset: int = Query(0, ge=0), limit: int = Query(20, ge=1, le=100)):
    records = safe_read(evidence.decisions)
    return {
        "source_experiment": "phase8-decisions-baaba3374718",
        "total": len(records),
        "offset": offset,
        "items": records[offset : offset + limit],
    }
