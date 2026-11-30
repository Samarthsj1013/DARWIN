"""Research-only environmental fingerprints, isolated from simulator metadata."""

import math
from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

from darwin.adaptation.contracts import FEATURES, timestamp
from darwin.data import NUMERIC

VERSION = "darwin-environment-v1"


@dataclass(frozen=True)
class Fingerprint:
    version: str
    cutoff: str
    family: str
    schema: tuple[str, ...]
    values: dict[str, float | None]
    counts: dict[str, int]

    def record(self):
        return asdict(self)


def fingerprint(frame, cutoff, family, probabilities=None, horizon_hours=3.0):
    """Summarize an explicitly whitelisted schema, excluding future events and labels."""
    cutoff = timestamp(cutoff)
    if horizon_hours <= 0 or not set(
        FEATURES + ["timestamp", "fraud", "label_available_at"]
    ) <= set(frame):
        raise ValueError("invalid schema or label horizon")
    data = frame.copy()
    data["timestamp"] = pd.to_datetime(data.timestamp, utc=True, errors="raise")
    data["label_available_at"] = pd.to_datetime(data.label_available_at, utc=True, errors="coerce")
    visible = data.timestamp <= cutoff
    data = data.loc[visible].copy()
    values = {}
    for col in NUMERIC:
        x = pd.to_numeric(data[col], errors="coerce").replace([np.inf, -np.inf], np.nan)
        values[f"{col}.mean"] = float(x.mean()) if x.notna().any() else None
        values[f"{col}.missing"] = float(x.isna().mean()) if len(x) else None
    for col, categories in {
        "merchant": ("retail", "travel", "food"),
        "channel": ("online", "card"),
        "region": ("north", "south", "west"),
    }.items():
        for category in categories:
            values[f"{col}.{category}"] = (
                float(data[col].eq(category).mean()) if len(data) else None
            )
        values[f"{col}.missing"] = float(data[col].isna().mean()) if len(data) else None
    mature = data.timestamp <= cutoff - pd.Timedelta(hours=horizon_hours)
    arrived = (
        (data.label_available_at >= data.timestamp)
        & (data.label_available_at <= data.timestamp + pd.Timedelta(hours=horizon_hours))
        & (data.label_available_at <= cutoff)
    )
    eligible = data.loc[mature & arrived & data.fraud.isin([0, 1])]
    values["label.coverage"] = len(eligible) / int(mature.sum()) if mature.any() else None
    values["label.prevalence"] = float(eligible.fraud.mean()) if len(eligible) else None
    if probabilities is not None:
        p = np.asarray(probabilities, dtype=float)
        if len(p) != len(frame) or not np.isfinite(p).all() or ((p < 0) | (p > 1)).any():
            raise ValueError("probabilities must align with all rows and be finite probabilities")
        p = p[visible.to_numpy()]
        values["prediction.mean"] = float(p.mean()) if len(p) else None
    else:
        values["prediction.mean"] = None
    return Fingerprint(
        VERSION,
        cutoff.isoformat(),
        family,
        tuple(FEATURES),
        values,
        {
            "events": len(data),
            "mature": int(mature.sum()),
            "labeled": len(eligible),
            "positive": int(eligible.fraud.sum()),
            "negative": int((eligible.fraud == 0).sum()),
        },
    )


def distance(a, b, scales, weights=None, minimum_overlap=0.7, method="euclidean"):
    """Fixed, development-supplied scales; missing values are excluded, never zero-filled."""
    if a.version != b.version or a.family != b.family or a.schema != b.schema:
        return None, 0.0, "incompatible fingerprint, model family or schema"
    weights = weights or {}
    keys = sorted(set(a.values) | set(b.values))
    total = sum(weights.get(k, 1.0) for k in keys)
    shared = [k for k in keys if a.values.get(k) is not None and b.values.get(k) is not None]
    overlap = sum(weights.get(k, 1.0) for k in shared) / total if total else 0
    if not shared or overlap < minimum_overlap:
        return None, overlap, "insufficient shared evidence"
    if any(k not in scales or not math.isfinite(scales[k]) or scales[k] <= 0 for k in shared):
        raise ValueError("finite positive development scales are required")
    if any(not math.isfinite(weights.get(k, 1.0)) or weights.get(k, 1.0) <= 0 for k in keys):
        raise ValueError("weights must be positive and finite")
    if any(not math.isfinite(a.values[k]) or not math.isfinite(b.values[k]) for k in shared):
        raise ValueError("fingerprint values must be finite")
    diffs = [abs(a.values[k] - b.values[k]) / scales[k] for k in shared]
    w = [weights.get(k, 1.0) for k in shared]
    if method == "euclidean":
        value = math.sqrt(sum(x * x * y for x, y in zip(diffs, w, strict=True)) / sum(w))
    elif method == "manhattan":
        value = sum(x * y for x, y in zip(diffs, w, strict=True)) / sum(w)
    else:
        raise ValueError("unknown distance")
    return value, overlap, None
