"""Numerical and temporal safety of local research explanations."""

import json
import subprocess
import sys

import joblib
import numpy as np
import pytest
from scipy.special import logit
from sklearn.dummy import DummyClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline

from darwin.adaptation.engine import SigmoidCandidate, incremental_candidate, train_model
from darwin.baseline import preprocessing
from darwin.data import generate
from darwin.explainability.evidence import explain_evidence
from darwin.explainability.prediction import (
    Reference,
    _pipeline,
    explain,
    global_summary,
    prepare_reference,
)
from darwin.registry.store import Registry


@pytest.fixture(scope="module")
def data():
    return generate(1600, 0.08, 878, 1)


@pytest.mark.parametrize("family", ["logistic", "forest", "sgd", "dummy", "sigmoid"])
def test_explanation_reconstructs_actual_output_and_maps_features(data, family):
    if family == "sgd":
        _, model, _ = incremental_candidate(data.iloc[:500], data.iloc[500:700], 17)
    elif family == "sigmoid":
        base = train_model("logistic", data.iloc[:500], 17)
        _, _, features = _pipeline(base)
        p = base.predict_proba(data.iloc[500:700][features])[:, 1]
        calibrator = LogisticRegression().fit(
            logit(np.clip(p, 1e-6, 1 - 1e-6)).reshape(-1, 1), data.iloc[500:700].fraud
        )
        model = SigmoidCandidate(base, calibrator)
    elif family == "dummy":
        model = Pipeline([("preprocess", preprocessing("synthetic")), ("model", DummyClassifier())])
        model.fit(
            data.iloc[:700][
                [
                    "amount",
                    "account_age_days",
                    "frequency",
                    "historical_spend",
                    "device_familiarity",
                    "hour",
                    "merchant",
                    "channel",
                    "region",
                ]
            ],
            data.iloc[:700].fraud,
        )
    else:
        model = train_model(family, data.iloc[:700], 17)
    _, _, features = _pipeline(model)
    spec = Reference(
        "train-reference",
        str(data.timestamp.iloc[199]),
        str(data.timestamp.iloc[900]),
        str(data.timestamp.iloc[699]),
        12,
        17,
        str(data.timestamp.iloc[700]),
    )
    background, info = prepare_reference(data.iloc[:200], features, spec)
    row = data.iloc[900]
    record = explain(
        model,
        row,
        background,
        info,
        model_id=family,
        observation_id="example",
        at=str(row.timestamp),
    )
    assert record["reconstruction_error"] < 1e-8
    assert set(record["contributions"]) == set(features)
    assert np.isclose(record["probability"], model.predict_proba(data.iloc[[900]][features])[0, 1])
    repeated = explain(
        model,
        row,
        background,
        info,
        model_id=family,
        observation_id="example",
        at=str(row.timestamp),
    )
    assert {k: v for k, v in record.items() if k != "created_at"} == {
        k: v for k, v in repeated.items() if k != "created_at"
    }
    assert global_summary([record, record])["n"] == 2
    if family == "logistic":
        first = explain(
            model, row, background, info, model_id="ab", observation_id="c", at=str(row.timestamp)
        )
        second = explain(
            model, row, background, info, model_id="a", observation_id="bc", at=str(row.timestamp)
        )
        assert first["explanation_id"] != second["explanation_id"]


def test_reference_rejects_future_and_mutation(data):
    model = train_model("logistic", data.iloc[:700], 3)
    _, _, features = _pipeline(model)
    spec = Reference(
        "reference",
        str(data.timestamp.iloc[100]),
        str(data.timestamp.iloc[900]),
        str(data.timestamp.iloc[699]),
        model_available_at=str(data.timestamp.iloc[700]),
    )
    with pytest.raises(ValueError, match="unavailable"):
        prepare_reference(data.iloc[:200], features, spec)
    missing_availability = Reference(
        "reference",
        str(data.timestamp.iloc[100]),
        str(data.timestamp.iloc[900]),
        str(data.timestamp.iloc[699]),
    )
    with pytest.raises(ValueError, match="availability"):
        prepare_reference(data.iloc[:100], features, missing_availability)
    reference, info = prepare_reference(data.iloc[:100], features, spec)
    reference.iloc[0, 0] = 999999
    with pytest.raises(ValueError, match="fingerprint"):
        explain(
            model,
            data.iloc[900],
            reference,
            info,
            model_id="x",
            observation_id="y",
            at=str(data.timestamp.iloc[900]),
        )


def test_missing_values_and_unseen_category_use_fitted_transform(data):
    model = train_model("logistic", data.iloc[:700], 19)
    _, _, features = _pipeline(model)
    spec = Reference(
        "reference",
        str(data.timestamp.iloc[199]),
        str(data.timestamp.iloc[900]),
        str(data.timestamp.iloc[699]),
        model_available_at=str(data.timestamp.iloc[700]),
    )
    reference, info = prepare_reference(data.iloc[:200], features, spec)
    row = data.iloc[900].copy()
    row["amount"] = np.nan
    row["merchant"] = "unseen-category"
    record = explain(
        model,
        row,
        reference,
        info,
        model_id="v1",
        observation_id="missing",
        at=str(row.timestamp),
        include_values=True,
    )
    assert record["feature_values"]["amount"] is None
    assert record["reconstruction_error"] < 1e-8
    assert set(feature for _, feature in record["transformed_mapping"]) == set(features)


def test_evidence_excludes_hidden_and_unavailable(data):
    at = str(data.timestamp.iloc[500])
    record = explain_evidence(
        "memory",
        {
            "status": "fallback",
            "as_of": at,
            "hidden_regime": "secret",
            "accepted": [
                {"id": "future", "available_at": str(data.timestamp.iloc[600]), "improvement": 3}
            ],
        },
        at,
        created_at=at,
    )
    assert "hidden_regime" not in record.evidence
    assert record.evidence["accepted"] == [None]
    with pytest.raises(ValueError, match="unavailable"):
        explain_evidence("drift", {"at": str(data.timestamp.iloc[600])}, at)


def test_drift_and_lifecycle_explanations_retain_only_recorded_evidence(data):
    at = str(data.timestamp.iloc[500])
    drift = explain_evidence(
        "drift",
        {
            "detector": "ks",
            "signal": "amount",
            "state": "detection",
            "effect": 0.4,
            "direction": "increased",
            "reference_n": 200,
            "current_n": 100,
            "hidden_regime": "concealed",
        },
        at,
    )
    assert drift.evidence["direction"] == "increased"
    assert "hidden_regime" not in drift.evidence
    assert "concept" not in drift.summary.lower()
    rollback = explain_evidence(
        "lifecycle", {"at": at, "event": "rollback", "previous": "v2", "active": "v1", "seq": 5}, at
    )
    assert rollback.evidence["previous"] == "v2"
    assert rollback.evidence["active"] == "v1"


def test_candidate_and_adaptation_require_available_evidence(data):
    at = str(data.timestamp.iloc[500])
    future = str(data.timestamp.iloc[600])
    for kind in ("candidate", "adaptation", "memory"):
        with pytest.raises(ValueError, match="availability"):
            explain_evidence(kind, {"status": "rejected"}, at)
        with pytest.raises(ValueError, match="unavailable"):
            explain_evidence(kind, {"status": "rejected", "available_at": future}, at)
    candidate = explain_evidence(
        "candidate",
        {
            "available_at": at,
            "candidate_id": "v2",
            "status": "rejected",
            "reason": "insufficient evidence",
            "metrics": {"f1": 0.3},
        },
        at,
    )
    assert candidate.evidence["metrics"]["f1"] == 0.3
    assert "insufficient evidence" in candidate.summary


def test_registry_cli_validates_artifact_and_future_rows(tmp_path, data):
    model = train_model("logistic", data.iloc[:700], 17)
    artifact = tmp_path / "model.joblib"
    joblib.dump(model, artifact)
    _, _, features = _pipeline(model)
    r = Registry(tmp_path / "models.sqlite", tmp_path)
    r.register(
        "v1",
        artifact,
        {
            "family": "logistic",
            "feature_schema": features,
            "preprocessing": "fitted",
            "calibration": "none",
            "threshold": 0.5,
            "training_cutoff": str(data.timestamp.iloc[699]),
            "model_available_at": str(data.timestamp.iloc[700]),
        },
    )
    r.register(
        "v2",
        artifact,
        {
            "family": "logistic",
            "feature_schema": ["incompatible"],
            "preprocessing": "fitted",
            "calibration": "none",
            "threshold": 0.5,
            "training_cutoff": str(data.timestamp.iloc[699]),
            "model_available_at": str(data.timestamp.iloc[700]),
        },
    )
    r.close()
    data.iloc[:200].to_csv(tmp_path / "reference.csv", index=False)
    data.iloc[900:901].to_csv(tmp_path / "observation.csv", index=False)
    command = [
        sys.executable,
        "-m",
        "darwin.explainability.cli",
        "prediction",
        "--database",
        str(tmp_path / "models.sqlite"),
        "--artifact-root",
        str(tmp_path),
        "--model",
        "v1",
        "--reference",
        str(tmp_path / "reference.csv"),
        "--reference-id",
        "train",
        "--cutoff",
        str(data.timestamp.iloc[199]),
        "--observations",
        str(tmp_path / "observation.csv"),
        "--at",
        str(data.timestamp.iloc[900]),
        "--trust-artifact",
        "--output",
        str(tmp_path / "explanation.json"),
    ]
    subprocess.run(command, check=True, capture_output=True, text=True)
    record = json.loads((tmp_path / "explanation.json").read_text(encoding="utf-8"))
    assert record["model_id"] == "v1" and record["feature_values"] is None
    assert record["reconstruction_error"] < 1e-8
    incompatible = command.copy()
    incompatible[incompatible.index("v1")] = "v2"
    incompatible[-1] = str(tmp_path / "incompatible.json")
    assert subprocess.run(incompatible, capture_output=True, text=True).returncode != 0
    artifact.write_bytes(b"corrupt")
    command[-1] = str(tmp_path / "bad.json")
    assert subprocess.run(command, capture_output=True, text=True).returncode != 0
    assert not (tmp_path / "bad.json").exists()
