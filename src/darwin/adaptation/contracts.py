"""Research request contracts and chronological, availability-aware data partitions."""

import hashlib
import json
import uuid
from dataclasses import asdict, dataclass, field
from pathlib import Path

import pandas as pd

from darwin.adaptation.strategies import CATALOG
from darwin.data import CATEGORICAL, NUMERIC

FEATURES = NUMERIC + CATEGORICAL

STRATEGIES = frozenset(CATALOG)


@dataclass(frozen=True)
class Request:
    champion_id: str
    operator: str
    authorization_reason: str
    trigger_source: str
    historical_end: str
    fit_cutoff: str
    calibration_cutoff: str
    threshold_cutoff: str
    comparison_cutoff: str
    requested_at: str
    permitted_strategies: tuple[str, ...]
    request_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    mode: str = "observation_only"
    experimental_trigger_enabled: bool = False
    incident_id: str | None = None
    evidence: dict = field(default_factory=dict)
    objective: str = "average_precision"
    train_budget: int = 6
    evaluation_budget: int = 7
    min_total: int = 500
    min_positive: int = 20
    min_negative: int = 100
    label_horizon_hours: float = 3.0
    min_label_coverage: float = 0.9
    min_improvement: float = 0.005
    recent_count: int = 4000
    recent_hours: float | None = None
    seed: int = 42
    false_positive_cost: float = 1.0
    false_negative_cost: float = 10.0
    compute_weight: float = 0.0
    threshold_objective: str = "f1"
    threshold_constraint: float = 0.5
    max_f1_degradation: float = 0.05
    max_training_seconds: float = 300.0
    quality_ok: bool = True
    unresolved_failure: bool = False


def timestamp(value):
    result = pd.Timestamp(value)
    if pd.isna(result) or result.tzinfo is None:
        raise ValueError("timestamps must be valid and timezone-aware")
    return result.tz_convert("UTC")


def validate_request(request):
    if not request.request_id or not request.champion_id:
        return "incompatible model or data", "missing request or champion identifier"
    if (
        request.mode != "offline_research"
        or not request.operator.strip()
        or not request.authorization_reason.strip()
    ):
        return (
            "authorisation required",
            "explicit operator and offline research authorization required",
        )
    if request.trigger_source not in {"operator", "experimental", "detector"}:
        return "authorisation required", "unrecognized trigger source"
    if request.trigger_source == "experimental" and not request.experimental_trigger_enabled:
        return "authorisation required", "experimental trigger is not enabled"
    if request.objective not in {"average_precision", "f1", "brier"}:
        return "incompatible model or data", "unsupported objective"
    if len(set(request.permitted_strategies)) != len(request.permitted_strategies):
        return "incompatible model or data", "duplicate strategies"
    if not request.permitted_strategies or not set(request.permitted_strategies) <= STRATEGIES:
        return "incompatible model or data", "missing or unsupported strategy"
    if (
        request.threshold_objective
        not in {"f1", "recall_at_precision", "precision_at_recall", "cost"}
        or not 0 <= request.threshold_constraint <= 1
    ):
        return "incompatible model or data", "unsupported threshold policy"
    if (
        not 0 < request.label_horizon_hours < float("inf")
        or not 0 < request.min_label_coverage <= 1
    ):
        return "incompatible model or data", "invalid label maturity policy"
    if request.max_f1_degradation < 0 or request.max_training_seconds <= 0:
        return "budget exceeded", "invalid resource or secondary constraint"
    if request.train_budget < 0 or request.evaluation_budget < 1:
        return "budget exceeded", "invalid resource budget"
    if min(request.min_total, request.min_positive, request.min_negative, request.recent_count) < 1:
        return "incompatible model or data", "invalid evidence or recent window"
    if (
        request.min_improvement < 0
        or min(request.false_positive_cost, request.false_negative_cost, request.compute_weight) < 0
    ):
        return "incompatible model or data", "invalid objective or cost parameters"
    try:
        boundaries = [
            timestamp(getattr(request, k))
            for k in (
                "historical_end",
                "fit_cutoff",
                "calibration_cutoff",
                "threshold_cutoff",
                "comparison_cutoff",
            )
        ]
        if not all(a < b for a, b in zip(boundaries, boundaries[1:], strict=False)):
            return "incompatible model or data", "chronological boundaries must increase strictly"
        if not boundaries[1] <= timestamp(request.requested_at) < boundaries[2]:
            return (
                "incompatible model or data",
                "request must follow fit cutoff and precede calibration end",
            )
    except (ValueError, TypeError):
        return "incompatible model or data", "invalid timestamps"
    if not request.quality_ok:
        return "data quality remediation required", "quality check failed"
    if request.unresolved_failure:
        return "continue monitoring", "unresolved prior failure"
    return "eligible for controlled candidate evaluation", None


def append_audit(path, event):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as f:
        f.write(json.dumps(event, sort_keys=True, default=str) + "\n")


def dataset_hash(df):
    return hashlib.sha256(df.to_csv(index=False).encode("utf-8")).hexdigest()


def partitions(df, request, observed_at):
    """Return only data available at each cutoff; final-period rows are never selected."""
    required = {"transaction_id", "timestamp", "label_available_at", "fraud", *FEATURES}
    if not required <= set(df.columns):
        raise ValueError("feature schema incompatible")
    if df.transaction_id.duplicated().any():
        raise ValueError("duplicate transaction identifier")
    data = df.copy()
    data["timestamp"] = pd.to_datetime(data.timestamp, utc=True, errors="coerce")
    data["label_available_at"] = pd.to_datetime(data.label_available_at, utc=True, errors="coerce")
    if data.timestamp.isna().any() or (
        data.label_available_at.dropna().index.difference(data.index).size
    ):
        raise ValueError("invalid event timestamps")
    observed_at = timestamp(observed_at)
    data = data[data.timestamp <= observed_at].copy()
    visible_labels = data.label_available_at.notna() & (data.label_available_at <= observed_at)
    if ((data.label_available_at < data.timestamp) & visible_labels).any():
        raise ValueError("label before event")
    if not data.loc[visible_labels, "fraud"].dropna().isin([0, 1]).all():
        raise ValueError("invalid label")
    bounds = {
        k: timestamp(getattr(request, k))
        for k in (
            "historical_end",
            "fit_cutoff",
            "calibration_cutoff",
            "threshold_cutoff",
            "comparison_cutoff",
        )
    }
    observed_at = timestamp(observed_at)
    data = data.sort_values(["timestamp", "transaction_id"], kind="stable")
    out = {}
    details = {}
    for name, lower, upper in [
        ("historical", None, bounds["historical_end"]),
        ("adaptation", bounds["historical_end"], bounds["fit_cutoff"]),
        ("calibration", bounds["fit_cutoff"], bounds["calibration_cutoff"]),
        ("threshold", bounds["calibration_cutoff"], bounds["threshold_cutoff"]),
        ("comparison", bounds["threshold_cutoff"], bounds["comparison_cutoff"]),
    ]:
        raw = data[data.timestamp <= min(upper, observed_at)]
        if lower is not None:
            raw = raw[raw.timestamp > lower]
        # Historical and adaptation data are both restricted by fit time.
        label_cutoff = bounds["fit_cutoff"] if name in {"historical", "adaptation"} else upper
        cutoff = min(label_cutoff, observed_at)
        horizon = pd.Timedelta(hours=request.label_horizon_hours)
        mature = raw[raw.timestamp <= cutoff - horizon]
        eligible = mature[
            mature.label_available_at.notna()
            & (mature.label_available_at <= mature.timestamp + horizon)
            & (mature.label_available_at <= cutoff)
            & mature.fraud.notna()
        ]
        coverage = len(eligible) / len(mature) if len(mature) else 0.0
        out[name] = eligible.copy()
        details[name] = {
            "start_exclusive": lower.isoformat() if lower is not None else None,
            "end_inclusive": upper.isoformat(),
            "observed_cutoff": cutoff.isoformat(),
            "events_total": len(raw),
            "mature_events": len(mature),
            "not_yet_mature": len(raw) - len(mature),
            "unobserved_within_horizon": len(mature) - len(eligible),
            "coverage": coverage,
            "horizon_hours": request.label_horizon_hours,
            "maturity_status": "adequate"
            if coverage >= request.min_label_coverage and len(mature)
            else "incomplete_or_insufficient",
            "eligible": len(eligible),
            "excluded": len(raw) - len(eligible),
            "positive": int(eligible.fraud.sum()),
            "negative": int((eligible.fraud == 0).sum()),
            "sha256": dataset_hash(eligible),
        }
    return out, details


def sufficient(frame, request):
    return (
        len(frame) >= request.min_total
        and int(frame.fraud.sum()) >= request.min_positive
        and int((frame.fraud == 0).sum()) >= request.min_negative
    )


def request_record(request):
    return asdict(request)
