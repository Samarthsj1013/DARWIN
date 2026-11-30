"""Fitted-pipeline explanations with explicit, time-bounded backgrounds."""

import hashlib
import json
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

import numpy as np
import pandas as pd
from pydantic import BaseModel, ConfigDict
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression, SGDClassifier
from sklearn.pipeline import Pipeline

from darwin.adaptation.contracts import timestamp
from darwin.adaptation.engine import SigmoidCandidate


@dataclass(frozen=True)
class Reference:
    dataset_id: str
    cutoff: str
    decision_at: str
    model_cutoff: str
    sample_size: int = 32
    seed: int = 42
    model_available_at: str | None = None


class PredictionRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: str
    explanation_id: str
    type: str
    status: str
    model_id: str
    observation_id: str
    at: str
    created_at: str
    source_fingerprint: str
    probability: float
    threshold: float
    predicted_class: int
    method: str
    scale: str
    baseline: float
    explained_output: float
    contributions: dict[str, float]
    feature_values: dict | None
    transformed_mapping: list[tuple[str, str]] | None
    reconstruction_error: float
    reference: dict
    summary: str
    limitations: list[str]


class GlobalRecord(BaseModel):
    model_config = ConfigDict(extra="forbid")
    schema_version: str
    explanation_id: str
    type: str
    created_at: str
    evidence_cutoff: str
    source_fingerprint: str
    model_id: str
    method: str
    scale: str
    reference: dict
    n: int
    ranking: list[dict]
    summary: str
    limitations: list[str]


def prepare_reference(frame, features, spec):
    if not spec.dataset_id or not len(frame) or "timestamp" not in frame:
        raise ValueError("identified timestamped reference data required")
    if not features or len(set(features)) != len(features) or not set(features) <= set(frame):
        raise ValueError("reference feature schema mismatch")
    if spec.sample_size < 1:
        raise ValueError("sample size must be positive")
    if spec.model_available_at is None:
        raise ValueError("model availability time must be explicitly supplied")
    cutoff, decision, model_cutoff, model_available = map(
        timestamp, (spec.cutoff, spec.decision_at, spec.model_cutoff, spec.model_available_at)
    )
    if (
        cutoff > decision
        or cutoff > model_cutoff
        or model_available < model_cutoff
        or model_available > decision
    ):
        raise ValueError("reference cutoff exceeds decision or model availability cutoff")
    times = pd.to_datetime(frame["timestamp"], utc=True, errors="coerce")
    if times.isna().any() or (times > cutoff).any():
        raise ValueError("reference contains unavailable or invalid events")
    count = min(len(frame), spec.sample_size)
    indices = np.sort(np.random.default_rng(spec.seed).choice(len(frame), count, replace=False))
    selected = frame.iloc[indices][features].copy()
    digest = hashlib.sha256(selected.to_csv(index=False).encode("utf-8")).hexdigest()
    return selected, {
        "dataset_id": spec.dataset_id,
        "start": times.min().isoformat(),
        "end": times.max().isoformat(),
        "cutoff": cutoff.isoformat(),
        "model_cutoff": model_cutoff.isoformat(),
        "model_available_at": model_available.isoformat(),
        "sample_size": count,
        "sampling": "seeded_without_replacement",
        "seed": spec.seed,
        "feature_schema": features,
        "sha256": digest,
    }


def _pipeline(model):
    if isinstance(model, SigmoidCandidate):
        transformer, _, features = _pipeline(model.base)
        if not hasattr(model.calibrator, "classes_"):
            raise ValueError("fitted sigmoid calibrator required")
        return transformer, model, features
    if not isinstance(model, Pipeline) or list(model.named_steps) != ["preprocess", "model"]:
        raise ValueError("unsupported fitted pipeline or model transformation")
    transformer, estimator = model.named_steps["preprocess"], model.named_steps["model"]
    if not hasattr(transformer, "feature_names_in_") or not hasattr(estimator, "classes_"):
        raise ValueError("fitted model and preprocessing required")
    if list(estimator.classes_) != [0, 1]:
        raise ValueError("binary classes 0 and 1 required")
    return transformer, estimator, list(transformer.feature_names_in_)


def _mapping(transformer, features):
    names = list(transformer.get_feature_names_out())
    mapping = []
    for name, fitted, columns in transformer.transformers_:
        if name == "remainder" or fitted == "drop" or not len(columns):
            continue
        sl = transformer.output_indices_[name]
        outputs = names[sl]
        for output in outputs:
            stripped = output.split("__", 1)[-1]
            matches = [
                str(c) for c in columns if stripped == str(c) or stripped.startswith(str(c) + "_")
            ]
            if len(matches) != 1:
                raise ValueError("ambiguous transformed feature mapping")
            mapping.append((output, matches[0]))
    if len(mapping) != len(names) or not set(x[1] for x in mapping) <= set(features):
        raise ValueError("unsupported transformed feature mapping")
    return mapping


def _dense(matrix):
    return matrix.toarray() if hasattr(matrix, "toarray") else np.asarray(matrix)


def explain(
    model,
    observation,
    reference,
    reference_info,
    *,
    model_id,
    observation_id,
    at,
    threshold=0.5,
    include_values=False,
):
    transformer, estimator, features = _pipeline(model)
    if not model_id or not observation_id or not 0 <= threshold <= 1:
        raise ValueError("model, observation and valid threshold required")
    if timestamp(reference_info["cutoff"]) > timestamp(at) or timestamp(
        reference_info["model_available_at"]
    ) > timestamp(at):
        raise ValueError("reference or model unavailable at prediction time")
    observation_keys = observation.index if isinstance(observation, pd.Series) else observation
    if list(reference.columns) != features or not set(features) <= set(observation_keys):
        raise ValueError("feature schema mismatch")
    digest = hashlib.sha256(reference.to_csv(index=False).encode("utf-8")).hexdigest()
    if digest != reference_info["sha256"] or reference_info["feature_schema"] != features:
        raise ValueError("reference fingerprint or schema mismatch")
    x = pd.DataFrame([observation])[features]
    probability = float(model.predict_proba(x)[0, 1])
    if isinstance(estimator, (LogisticRegression, SGDClassifier)):
        if isinstance(estimator, SGDClassifier) and estimator.loss != "log_loss":
            raise ValueError("SGD probability explanation requires log_loss")
        mapping = _mapping(transformer, features)
        transformed = _dense(transformer.transform(x))[0]
        reference_transformed = _dense(transformer.transform(reference)).mean(axis=0)
        coefficients = estimator.coef_[0]
        values = (transformed - reference_transformed) * coefficients
        baseline = float(estimator.intercept_[0] + reference_transformed @ coefficients)
        explained = float(estimator.decision_function(transformer.transform(x))[0])
        groups = {feature: 0.0 for feature in features}
        for (_, feature), value in zip(mapping, values, strict=True):
            groups[feature] += float(value)
        method, scale = "linear_reference_decomposition", "log_odds"
    elif isinstance(estimator, DummyClassifier):
        if estimator.strategy not in {"prior", "most_frequent", "constant"}:
            raise ValueError("stochastic dummy classifier is unsupported")
        baseline = explained = probability
        groups = dict.fromkeys(features, 0.0)
        mapping = None
        method, scale = "constant_baseline", "probability"
    elif isinstance(estimator, (RandomForestClassifier, SigmoidCandidate)):
        # Deterministic interventional replacement; telescopes exactly but is order-dependent.
        work = reference.copy()
        baseline = float(model.predict_proba(work)[:, 1].mean())
        previous = baseline
        groups = {}
        for feature in features:
            work[feature] = x.iloc[0][feature]
            current = float(model.predict_proba(work)[:, 1].mean())
            groups[feature] = current - previous
            previous = current
        explained = probability
        mapping = None
        method, scale = "ordered_reference_replacement", "probability"
    else:
        raise ValueError("unsupported model family")
    error = abs(baseline + sum(groups.values()) - explained)
    if error > 1e-8:
        raise ArithmeticError("additive reconstruction failed")
    identifier = hashlib.sha256(
        json.dumps(
            [
                model_id,
                observation_id,
                timestamp(at).isoformat(),
                digest,
                x.to_csv(index=False),
                threshold,
                method,
            ],
            separators=(",", ":"),
            allow_nan=False,
        ).encode()
    ).hexdigest()
    feature_values = None
    if include_values:
        feature_values = {
            feature: None
            if pd.isna(x.iloc[0][feature])
            else x.iloc[0][feature].item()
            if isinstance(x.iloc[0][feature], np.generic)
            else x.iloc[0][feature]
            for feature in features
        }
    result = {
        "schema_version": "1.0",
        "explanation_id": identifier,
        "type": "prediction",
        "status": "available",
        "model_id": model_id,
        "observation_id": observation_id,
        "at": timestamp(at).isoformat(),
        "created_at": datetime.now(UTC).isoformat(),
        "source_fingerprint": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "probability": probability,
        "threshold": threshold,
        "predicted_class": int(probability >= threshold),
        "method": method,
        "scale": scale,
        "baseline": baseline,
        "explained_output": explained,
        "contributions": groups,
        "feature_values": feature_values,
        "transformed_mapping": mapping,
        "reconstruction_error": error,
        "reference": reference_info,
        "summary": (
            f"Model {model_id} produced probability {probability:.6f}; "
            f"contributions are in {scale}."
        ),
        "limitations": [
            "Associations are not causal effects.",
            "Reference choice affects attribution.",
            (
                "Ordered replacement is order-dependent and may create unrealistic combinations."
                if method == "ordered_reference_replacement"
                else "Constant predictors do not use input features."
                if method == "constant_baseline"
                else "Linear contributions explain log odds, not probability."
            ),
        ],
    }
    return PredictionRecord.model_validate(result).model_dump()


def global_summary(records):
    if not records:
        raise ValueError("at least one explanation required")
    signature = {
        (r["model_id"], r["method"], r["scale"], r["reference"]["sha256"]) for r in records
    }
    if len(signature) != 1:
        raise ValueError("incompatible model, method, scale or reference")
    features = list(records[0]["contributions"])
    if any(list(r["contributions"]) != features for r in records):
        raise ValueError("incompatible feature schema")
    summary = []
    for feature in features:
        values = np.array([r["contributions"][feature] for r in records])
        summary.append(
            {
                "feature": feature,
                "mean_absolute": float(np.abs(values).mean()),
                "mean": float(values.mean()),
                "positive_fraction": float((values > 0).mean()),
            }
        )
    summary.sort(key=lambda row: (-row["mean_absolute"], row["feature"]))
    identifier = hashlib.sha256("".join(r["explanation_id"] for r in records).encode()).hexdigest()
    result = {
        "schema_version": "1.0",
        "explanation_id": identifier,
        "type": "global",
        "created_at": datetime.now(UTC).isoformat(),
        "evidence_cutoff": max(timestamp(r["at"]) for r in records).isoformat(),
        "source_fingerprint": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "model_id": records[0]["model_id"],
        "method": records[0]["method"],
        "scale": records[0]["scale"],
        "reference": records[0]["reference"],
        "n": len(records),
        "ranking": summary,
        "summary": (
            f"Mean absolute {records[0]['scale']} contributions across {len(records)} observations."
        ),
        "limitations": ["Global summaries describe the supplied cohort and are not causal."],
    }
    return GlobalRecord.model_validate(result).model_dump()
