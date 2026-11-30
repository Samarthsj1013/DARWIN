"""Explicitly authorized research wrapper; no detector integration or promotion."""

import io
import json
import time
import uuid
from dataclasses import replace

import joblib

from darwin.adaptation.contracts import FEATURES, partitions, timestamp, validate_request
from darwin.adaptation.engine import run_research, verify_artifact
from darwin.memory.fingerprint import fingerprint
from darwin.memory.retrieval import rank, retrieve
from darwin.memory.reuse import load_candidate
from darwin.memory.validation import validate_candidates


def run_memory_research(
    request,
    frame,
    champion,
    family,
    threshold,
    observed_at,
    output_root,
    store,
    stream,
    retrieval_policy,
    candidate_budget,
    *,
    enable_reuse=False,
    trust_artifacts=False,
    use_memory=True,
    bootstrap_draws=1000,
    record_experiences=True,
    max_training_observations=None,
    max_updates=None,
    max_experiment_seconds=None,
    registry=None,
):
    """Prioritize then invoke the existing engine; its validation remains mandatory.

    Caller supplies a research-only stream identifier and chronological simulated clock.
    Phase 6 applies a common conservative bootstrap gate after the Phase 5 point gate.
    """
    experiment_started = time.perf_counter()
    status, reason = validate_request(request)
    if reason:
        root, report = run_research(
            request, frame, champion, family, threshold, observed_at, output_root
        )
        return root, report, {"status": status, "reason": reason}
    if timestamp(observed_at) < timestamp(request.requested_at):
        raise ValueError("observed time precedes authorized request")
    for limit in (max_training_observations, max_updates):
        if limit is not None and (not isinstance(limit, int) or limit < 0):
            raise ValueError("observation and update budgets must be nonnegative integers")
    if max_experiment_seconds is not None and max_experiment_seconds <= 0:
        raise ValueError("duration budget must be positive")
    start = time.perf_counter()
    current = None
    if use_memory or record_experiences:
        current = fingerprint(
            frame, request.requested_at, family, horizon_hours=request.label_horizon_hours
        )
    retrieved = (
        retrieve(store, stream, request.requested_at, current, retrieval_policy)
        if use_memory
        else {"accepted": [], "rejected": [], "truncated": 0}
    )
    ranked_memory = retrieved
    reuse_candidates = []
    reuse_attempts = []
    if enable_reuse and "historical_reuse" not in request.permitted_strategies:
        raise ValueError("historical reuse must be explicitly permitted in the authorized request")
    if enable_reuse and use_memory and candidate_budget > 0:
        for row in retrieved["accepted"]:
            metadata = row["experience"]["metadata"].get("reuse_metadata")
            path = row["experience"]["metadata"].get("candidate_artifact")
            registry_id = row["experience"]["metadata"].get("registry_model_id")
            if registry is not None and registry_id:
                try:
                    registered = registry.model(registry_id)
                    if (
                        not registry.verify(registry_id)
                        or registered["sha256"] != metadata["artifact_sha256"]
                    ):
                        raise ValueError("registry artifact mismatch")
                    path = registered["artifact"]
                except (ValueError, KeyError, TypeError) as exc:
                    reuse_attempts.append(
                        {"experience_id": row["id"], "status": "rejected", "reason": str(exc)}
                    )
                    continue
            if not metadata or not path:
                continue
            started = time.perf_counter()
            try:
                if not 0 <= metadata["threshold"] <= 1:
                    raise ValueError("invalid historical threshold")
                expected = {
                    "family": family,
                    "feature_schema": {k: str(frame[k].dtype) for k in FEATURES},
                    "preprocessing": "median imputation, standard scaling, one-hot encoding",
                    "calibration": "none",
                    "threshold": metadata["threshold"],
                }
                model = load_candidate(
                    path, metadata, expected, request.requested_at, trust=trust_artifacts
                )
                if not hasattr(model, "predict_proba"):
                    raise ValueError("historical model lacks predict_proba")
                elapsed = time.perf_counter() - started
                reuse_candidates.append(
                    {
                        "strategy": "historical_reuse",
                        "model": model,
                        "family": metadata["family"],
                        "threshold": metadata["threshold"],
                        "training_seconds": 0.0,
                        "training_n": 0,
                        "updates": 0,
                        "loading_seconds": elapsed,
                        "historical_experience_id": row["id"],
                        "historical_candidate_id": row["experience"]["metadata"].get(
                            "candidate_id"
                        ),
                        "historical_artifact_sha256": metadata["artifact_sha256"],
                        "historical_artifact_path": path,
                        "historical_metadata": metadata,
                    }
                )
                reuse_attempts.append(
                    {"experience_id": row["id"], "status": "loaded", "loading_seconds": elapsed}
                )
                break
            except (ValueError, KeyError, OSError, TypeError) as exc:
                reuse_attempts.append(
                    {
                        "experience_id": row["id"],
                        "status": "rejected",
                        "reason": str(exc),
                        "loading_seconds": time.perf_counter() - started,
                    }
                )
    ordered = rank(
        request,
        ranked_memory,
        request.permitted_strategies,
        candidate_budget - len(reuse_candidates),
        retrieval_policy,
    )
    if max_training_observations is not None or max_updates is not None:
        try:
            eligible = partitions(frame, request, request.fit_cutoff)[0]
            historical_count = len(eligible["historical"])
            new_count = len(eligible["adaptation"])
            remaining_observations = max_training_observations
            remaining_updates = max_updates
            allowed = []
            for strategy in ordered["order"]:
                estimated = (
                    0 if strategy in {"threshold", "sigmoid"} else historical_count + new_count
                )
                if strategy.startswith("recent"):
                    estimated = min(estimated, request.recent_count)
                updates = 1 if strategy == "incremental_sgd" and new_count else 0
                if remaining_observations is not None and estimated > remaining_observations:
                    ordered["skipped"].append(
                        {"strategy": strategy, "reason": "estimated training-observation budget"}
                    )
                elif remaining_updates is not None and updates > remaining_updates:
                    ordered["skipped"].append(
                        {"strategy": strategy, "reason": "estimated update budget"}
                    )
                else:
                    allowed.append(strategy)
                    if remaining_observations is not None:
                        remaining_observations -= estimated
                    if remaining_updates is not None:
                        remaining_updates -= updates
            ordered["order"] = allowed
        except (ValueError, TypeError, KeyError):
            # The existing engine reports invalid input; never train to estimate a budget.
            ordered["skipped"].extend(
                {"strategy": strategy, "reason": "budget evidence unavailable"}
                for strategy in ordered["order"]
            )
            ordered["order"] = []
    retrieval_seconds = time.perf_counter() - start
    selected = ("none", *ordered["order"], *(("historical_reuse",) if reuse_candidates else ()))
    revised = replace(
        request,
        permitted_strategies=selected,
        evaluation_budget=min(request.evaluation_budget, candidate_budget + 1),
    )
    root, report = run_research(
        revised,
        frame,
        champion,
        family,
        threshold,
        observed_at,
        output_root,
        historical_candidates=reuse_candidates,
        trust_historical=trust_artifacts,
    )
    decision = {
        "status": ordered["status"],
        "ranking": ordered,
        "retrieval_seconds": retrieval_seconds,
        "historical_reuse_attempts": reuse_attempts,
        "candidate_budget": candidate_budget,
        "max_training_observations": max_training_observations,
        "max_updates": max_updates,
        "max_experiment_seconds": max_experiment_seconds,
        "duration_enforcement": "post-hoc, not preemptive",
        "retrieval": {
            "accepted": [
                {k: row[k] for k in ("id", "distance", "coverage")} for row in retrieved["accepted"]
            ],
            "rejected": retrieved["rejected"],
        },
        "independent_validation": "Phase 5 gate followed by adjusted paired block bootstrap",
        "experimental_only": True,
    }
    # The underlying Phase 5 report remains immutable historical evidence. A separate
    # Phase 6 result can only restrict its recommendations. All successfully evaluated
    # candidates participate in the multiple-candidate correction.
    gate = {}
    phase6_recommendation = "champion retained"
    if report["status"] == "completed" and request.objective == "average_precision":
        comparison = partitions(frame, request, request.comparison_cutoff)[0]["comparison"]
        candidates = {}
        failures = {}
        for item in report["candidates"]:
            path, digest = item.get("artifact_path"), item.get("artifact_sha256")
            if not path or not digest or "metrics" not in item:
                continue
            try:
                if not verify_artifact(path, digest):
                    raise ValueError("artifact checksum mismatch")
                raw = __import__("pathlib").Path(path).read_bytes()
                import hashlib

                if hashlib.sha256(raw).hexdigest() != digest:
                    raise ValueError("artifact changed during verification")
                model = joblib.load(io.BytesIO(raw))
                candidates[item["candidate_id"]] = {
                    "scores": model.predict_proba(comparison[FEATURES])[:, 1],
                    "threshold": item["threshold"],
                }
            except Exception as exc:
                failures[item["candidate_id"]] = {"status": "failed execution", "reason": str(exc)}
        gate = validate_candidates(
            comparison.fraud.to_numpy(),
            champion.predict_proba(comparison[FEATURES])[:, 1],
            candidates,
            block_size=min(100, len(comparison)),
            draws=bootstrap_draws,
            seed=request.seed,
            min_improvement=request.min_improvement,
            champion_threshold=threshold,
            max_f1_degradation=request.max_f1_degradation,
        )
        gate.update(failures)
        passing = [
            item
            for item in report["candidates"]
            if item.get("status") == "recommended for future review"
            and gate.get(item.get("candidate_id"), {}).get("status") == "passes research validation"
        ]
        if passing:
            passing.sort(
                key=lambda x: (
                    -(x["primary_improvement"] - request.compute_weight * x["training_n"] / 1000),
                    x["strategy"],
                    x["candidate_id"],
                )
            )
            phase6_recommendation = {
                "status": "recommended for future review",
                "candidate_id": passing[0]["candidate_id"],
                "strategy": passing[0]["strategy"],
            }
    if (
        max_experiment_seconds is not None
        and time.perf_counter() - experiment_started > max_experiment_seconds
    ):
        phase6_recommendation = "champion retained"
        decision["duration_budget_status"] = "budget exceeded"
    else:
        decision["duration_budget_status"] = "within budget or not configured"
    decision["validation"] = gate
    decision["recommendation"] = phase6_recommendation
    if request.objective != "average_precision":
        decision["validation_reason"] = (
            "Phase 6 bootstrap currently supports average precision only"
        )
    if not record_experiences:
        decision["experiment_seconds"] = time.perf_counter() - experiment_started
        with (root / "memory_decision.json").open("x", encoding="utf-8") as out:
            json.dump(decision, out, indent=2, allow_nan=False)
        report["phase5_recommendation"] = report["recommendation"]
        report["recommendation"] = phase6_recommendation
        return root, report, decision
    # Keep the memory record separate for each candidate, including rejected and failed attempts.
    # Availability refers to simulated time and is not an authenticated wall-clock assertion.
    recorded = report["candidates"] or [
        {"strategy": "none", "status": report["status"], "reason": report.get("reason")}
    ]
    decision["memory_experience_ids"] = {}
    for item in recorded:
        eid = uuid.uuid4().hex
        if item.get("candidate_id"):
            decision["memory_experience_ids"][item["candidate_id"]] = eid
        store.add_experience(
            eid,
            stream,
            request.requested_at,
            observed_at,
            request.requested_at,
            current.record(),
            {
                "request_id": request.request_id,
                "strategy": item.get("strategy"),
                "candidate_id": item.get("candidate_id"),
                "registry_model_id": item.get("candidate_id"),
                "parent_champion_id": request.champion_id,
                "model_configuration": item.get("model_configuration"),
                "training_sha256": item.get("training_sha256"),
                "source_sha256": item.get("source_sha256"),
                "candidate_artifact": item.get("artifact_path"),
                "artifact_sha256": item.get("artifact_sha256"),
                "reuse_metadata": {
                    "available_at": observed_at,
                    "family": item.get("family"),
                    "feature_schema": item.get("feature_schema"),
                    "preprocessing": item.get("preprocessing"),
                    "calibration": "sigmoid" if item.get("strategy") == "sigmoid" else "none",
                    "threshold": item.get("threshold"),
                    "artifact_sha256": item.get("artifact_sha256"),
                }
                if item.get("artifact_path")
                else None,
            },
        )
        available = request.comparison_cutoff if report["status"] == "completed" else observed_at
        partition = report.get("partitions", {}).get("comparison", {})
        payload = {
            "status": gate.get(item.get("candidate_id"), {}).get("status", item.get("status")),
            "phase5_status": item.get("status"),
            "reason": item.get("reason"),
            "improvement": item.get("primary_improvement"),
            "n": partition.get("eligible", 0),
            "positive": partition.get("positive", 0),
            "negative": partition.get("negative", 0),
            "training_seconds": item.get("training_seconds", 0),
            "evaluation_seconds": item.get("evaluation_seconds", 0),
            "metrics": item.get("metrics"),
            "champion_metrics": report.get("champion_metrics"),
            "brier_difference": item.get("brier_difference_from_champion"),
            "validation": gate.get(item.get("candidate_id")),
        }
        store.add_outcome(
            uuid.uuid4().hex,
            eid,
            "comparison" if report["status"] == "completed" else "failure",
            available,
            observed_at,
            payload,
        )
    if recorded and all(item.get("strategy") != "none" for item in recorded):
        eid = uuid.uuid4().hex
        store.add_experience(
            eid,
            stream,
            request.requested_at,
            observed_at,
            request.requested_at,
            current.record(),
            {
                "request_id": request.request_id,
                "strategy": "none",
                "champion_id": request.champion_id,
            },
        )
        store.add_outcome(
            uuid.uuid4().hex,
            eid,
            "comparison" if report["status"] == "completed" else "failure",
            request.comparison_cutoff if report["status"] == "completed" else observed_at,
            observed_at,
            {
                "decision": phase6_recommendation,
                "champion_metrics": report.get("champion_metrics"),
                "status": report["status"],
            },
        )
        decision["no_adaptation_experience_id"] = eid
    decision["experiment_seconds"] = time.perf_counter() - experiment_started
    with (root / "memory_decision.json").open("x", encoding="utf-8") as out:
        json.dump(decision, out, indent=2, allow_nan=False)
    report["phase5_recommendation"] = report["recommendation"]
    report["recommendation"] = phase6_recommendation
    return root, report, decision
