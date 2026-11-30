"""Allowlisted, time-filtered evidence records and deterministic summaries."""

import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field

from darwin.adaptation.contracts import timestamp


class Explanation(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: str = "1.0"
    explanation_id: str
    type: str
    created_at: str
    cutoff: str
    model_id: str | None = None
    subject_id: str | None = None
    method: str = "structured_evidence"
    evidence: dict
    summary: str
    limitations: list[str] = Field(default_factory=list)
    source_fingerprint: str | None = None


ALLOWED = {
    "drift": (
        "detector",
        "signal",
        "category",
        "state",
        "statistic",
        "p_value",
        "adjusted_p",
        "effect",
        "direction",
        "reference_mean",
        "current_mean",
        "effect_threshold",
        "threshold",
        "reference_n",
        "current_n",
        "persistence",
        "label_maturity",
        "reason",
        "classification",
        "supporting",
        "contradictory",
        "limitations",
        "limitation",
    ),
    "adaptation": (
        "status",
        "reason",
        "strategy",
        "request_id",
        "champion_id",
        "candidate_id",
        "authorization_reason",
        "candidate_budget",
        "training_seconds",
        "evaluation_seconds",
        "ranking",
        "order",
        "skipped",
        "evidence",
        "objective",
        "train_budget",
        "evaluation_budget",
        "mode",
        "trigger_source",
        "min_total",
        "min_positive",
        "min_negative",
        "min_label_coverage",
        "quality_ok",
        "partitions",
        "historical",
        "adaptation",
        "comparison",
        "eligible",
        "excluded",
        "positive",
        "negative",
        "coverage",
        "maturity_status",
        "candidates",
        "candidate_id",
        "recommendation",
    ),
    "memory": (
        "id",
        "distance",
        "coverage",
        "reason",
        "age_days",
        "retrospective_improvement",
        "strategy",
        "n",
        "positive",
        "negative",
        "improvement",
        "training_seconds",
        "evaluation_seconds",
        "fingerprint_version",
        "accepted",
        "rejected",
        "truncated",
        "status",
        "order",
        "skipped",
        "outcome",
        "experience",
        "metadata",
        "fingerprint",
        "version",
        "as_of",
        "available",
        "ingested",
        "payload",
        "kind",
        "outcomes",
        "retrieval",
        "ranking",
        "scores",
        "contributions",
        "weight",
        "value",
        "deterioration",
        "historical_reuse_attempts",
        "experience_id",
        "loading_seconds",
        "requires_independent_validation",
        "full_logistic",
        "recent_logistic",
        "alternative_forest",
        "incremental_sgd",
        "sigmoid",
        "threshold",
        "historical_reuse",
    ),
    "candidate": (
        "candidate_id",
        "parent_champion_id",
        "strategy",
        "status",
        "reason",
        "metrics",
        "primary_improvement",
        "brier_difference_from_champion",
        "comparison_ids_sha256",
        "secondary_f1_passed",
        "training_time_budget_passed",
        "training_seconds",
        "evaluation_seconds",
        "validation",
        "n",
        "positive",
        "negative",
        "average_precision",
        "precision",
        "recall",
        "f1",
        "roc_auc",
        "brier",
        "ece",
        "status",
        "uncertainty",
        "interval",
    ),
    "lifecycle": (
        "seq",
        "at",
        "event",
        "model",
        "request",
        "previous",
        "active",
        "decision",
        "reason",
        "assessment",
        "eligible",
        "reasons",
        "target",
        "action",
    ),
}


def _clean(value, allowed, cutoff):
    if isinstance(value, list):
        return [_clean(v, allowed, cutoff) for v in value]
    if isinstance(value, dict):
        for field in ("available", "available_at", "ingested", "at", "as_of", "timestamp"):
            if value.get(field) is not None and timestamp(value[field]) > cutoff:
                return None
        return {k: _clean(v, allowed, cutoff) for k, v in value.items() if k in allowed}
    if isinstance(value, str):
        return re.sub(r"(?i)\b[a-z]:[\\/][^\s,;]*|(?<!\w)/(?:[^/\s]+/)+[^/\s]*", "[path]", value)
    if value is None or isinstance(value, (int, float, bool)):
        return value
    raise ValueError("unsupported evidence type")


def explain_evidence(kind, evidence, cutoff, *, model_id=None, subject_id=None, created_at=None):
    if kind not in ALLOWED or not isinstance(evidence, dict):
        raise ValueError("unsupported evidence type")
    if kind in {"candidate", "memory", "adaptation"} and not any(
        evidence.get(field) is not None for field in ("available_at", "available", "as_of", "at")
    ):
        raise ValueError("decision evidence requires an explicit availability time")
    at = timestamp(cutoff)
    for field in ("available", "available_at", "ingested", "at", "as_of", "timestamp"):
        if evidence.get(field) is not None and timestamp(evidence[field]) > at:
            raise ValueError("evidence unavailable at cutoff")
    clean = _clean(evidence, frozenset(ALLOWED[kind]), at)
    encoded = json.dumps(clean, sort_keys=True, separators=(",", ":"), allow_nan=False)
    identity = hashlib.sha256((kind + at.isoformat() + encoded).encode()).hexdigest()
    status = (
        clean.get("status")
        or clean.get("classification")
        or clean.get("event")
        or clean.get("state")
        or "recorded"
    )
    reason = clean.get("reason")
    if reason is None and isinstance(clean.get("reasons"), list):
        reason = "; ".join(str(item) for item in clean["reasons"])
    text = f"{kind.capitalize()} evidence reports {status}."
    if reason:
        text += f" Recorded reason: {reason}."
    limitations = ["Evidence is an observation or local assertion, not a causal conclusion."]
    if kind == "drift":
        limitations.append("Phase 4.6 concept detector reliability remains failed.")
    if kind == "memory":
        limitations.append("Similarity is not a probability of future success.")
    return Explanation(
        explanation_id=identity,
        type=kind,
        created_at=created_at or datetime.now(UTC).isoformat(),
        cutoff=at.isoformat(),
        model_id=model_id,
        subject_id=subject_id,
        evidence=clean,
        summary=text,
        limitations=limitations,
        source_fingerprint=hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
    )
