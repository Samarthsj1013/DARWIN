"""Explicit import of completed offline candidate records into a simulation registry."""

from darwin.adaptation.contracts import timestamp


def register_candidate(registry, report, candidate_id, *, parent=None, experience_id=None):
    """Import an existing Phase 5 candidate; never approve or activate it.

    The research report is trusted local evidence, not authenticated provenance. Only a
    completed comparison supplies validation. Memory identifiers are references, not gates.
    """
    candidates = [c for c in report.get("candidates", []) if c.get("candidate_id") == candidate_id]
    if len(candidates) != 1:
        raise ValueError("candidate identifier missing or ambiguous")
    c = candidates[0]
    if report.get("status") != "completed" or not c.get("artifact_path"):
        raise ValueError("completed persisted candidate required")
    request = report["request"]
    if timestamp(request["threshold_cutoff"]) >= timestamp(request["comparison_cutoff"]):
        raise ValueError("invalid chronological comparison")
    part = report["partitions"]["comparison"]
    if c.get("comparison_ids_sha256") != report.get("comparison_ids_sha256"):
        raise ValueError("candidate comparison cohort mismatch")
    metadata = {
        "family": c["family"],
        "feature_schema": c["feature_schema"],
        "preprocessing": c["preprocessing"],
        "calibration": "sigmoid" if c["strategy"] == "sigmoid" else "none",
        "threshold": c["threshold"],
        "training_cutoff": request["threshold_cutoff"],
        "training_data_fingerprint": c.get("training_sha256"),
        "model_configuration": c.get("model_configuration"),
        "strategy": c["strategy"],
        "seed": c.get("seed"),
        "source_sha256": c.get("source_sha256"),
        "dependency_versions": c.get("environment"),
        "artifact_sha256": c["artifact_sha256"],
        "historical_experience_id": experience_id,
        "authorization_request_id": request["request_id"],
    }
    registry.register(candidate_id, c["artifact_path"], metadata, parent=parent)
    evidence = {
        "independent": True,
        "passed": c.get("status") == "recommended for future review",
        "n": part["eligible"],
        "positive": part["positive"],
        "negative": part["negative"],
        "data_quality": part.get("maturity_status") == "adequate",
        "metrics": c.get("metrics") or {},
        "resources": {"training_seconds": c.get("training_seconds")},
        "validation_start": request["threshold_cutoff"],
        "validation_end": request["comparison_cutoff"],
        "comparison_ids_sha256": c["comparison_ids_sha256"],
    }
    # The comparison starts exclusively after the threshold-selection cutoff.
    registry.validate(candidate_id, evidence)
    return candidate_id
