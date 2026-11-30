"""Candidate generation and immutable-champion research comparison."""

import hashlib
import io
import json
import time
import tracemalloc
import uuid
from pathlib import Path

import joblib
import numpy as np
from scipy.special import logit
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression, SGDClassifier
from sklearn.metrics import log_loss
from sklearn.pipeline import Pipeline

from darwin.adaptation.contracts import (
    FEATURES,
    append_audit,
    dataset_hash,
    partitions,
    request_record,
    sufficient,
    timestamp,
    validate_request,
)
from darwin.adaptation.strategies import CATALOG
from darwin.baseline import metrics, preprocessing, select_threshold
from darwin.core.diagnostics import environment_info
from darwin.streaming import calibration


def model_hash(model):
    stream = io.BytesIO()
    joblib.dump(model, stream)
    return hashlib.sha256(stream.getvalue()).hexdigest()


class SigmoidCandidate:
    def __init__(self, base, calibrator):
        self.base = base
        self.calibrator = calibrator

    def predict_proba(self, features):
        p = self.base.predict_proba(features)[:, 1]
        return self.calibrator.predict_proba(logit(np.clip(p, 1e-6, 1 - 1e-6)).reshape(-1, 1))


def train_model(family, frame, seed):
    if family == "logistic":
        estimator = LogisticRegression(class_weight="balanced", random_state=seed, max_iter=1000)
    elif family == "forest":
        estimator = RandomForestClassifier(
            n_estimators=50, class_weight="balanced", random_state=seed, n_jobs=1
        )
    else:
        raise ValueError("unsupported batch model family")
    model = Pipeline([("preprocess", preprocessing("synthetic")), ("model", estimator)])
    model.fit(frame[FEATURES], frame.fraud)
    return model


def incremental_candidate(historical, updates, seed):
    """Initial SGD baseline fits historical preprocessing; newly arrived IDs update once."""
    if historical.transaction_id.duplicated().any() or updates.transaction_id.duplicated().any():
        raise ValueError("duplicate incremental IDs")
    if set(historical.transaction_id) & set(updates.transaction_id):
        raise ValueError("incremental IDs overlap initial training")
    initial_started = time.perf_counter()
    transform = preprocessing("synthetic")
    x = transform.fit_transform(historical[FEATURES])
    estimator = SGDClassifier(loss="log_loss", random_state=seed, max_iter=1000, tol=1e-3)
    estimator.partial_fit(x, historical.fraud, classes=np.array([0, 1]))
    baseline = Pipeline([("preprocess", transform), ("model", estimator)])
    initial_seconds = time.perf_counter() - initial_started
    import copy

    candidate = copy.deepcopy(baseline)
    ordered = updates.sort_values(
        ["label_available_at", "timestamp", "transaction_id"], kind="stable"
    )
    update_started = time.perf_counter()
    if len(ordered):
        candidate.named_steps["model"].partial_fit(
            transform.transform(ordered[FEATURES]), ordered.fraud
        )
    return (
        baseline,
        candidate,
        {
            "initial_n": len(historical),
            "update_n": len(ordered),
            "update_batches": 1 if len(ordered) else 0,
            "initial_training_seconds": initial_seconds,
            "incremental_update_seconds": time.perf_counter() - update_started,
            "update_ids_sha256": dataset_hash(ordered[["transaction_id"]]),
        },
    )


def score(model, frame, threshold, request, prevalence):
    start = time.perf_counter()
    prob = model.predict_proba(frame[FEATURES])[:, 1]
    inference = time.perf_counter() - start
    y = frame.fraud.to_numpy(dtype=int)
    result = metrics(y, prob, threshold)
    result["log_loss"] = float(log_loss(y, prob, labels=[0, 1]))
    ref = float(np.mean((y - prevalence) ** 2))
    result["brier_skill"] = float(1 - result["brier"] / ref) if ref else None
    result["ece"] = calibration(
        [{"label": int(a), "probability": float(b)} for a, b in zip(y, prob, strict=True)]
    )["ece"]
    (tn, fp), (fn, tp) = result["confusion_matrix"]
    result["assumed_financial_cost"] = float(
        request.false_positive_cost * fp + request.false_negative_cost * fn
    )
    result["inference_seconds"] = inference
    return result


def persist_candidate(root, candidate, metadata):
    folder = Path(root) / metadata["candidate_id"]
    folder.mkdir(parents=True, exist_ok=False)
    target = folder / "candidate.joblib"
    with target.open("xb") as f:
        joblib.dump(candidate, f)
    metadata["artifact_sha256"] = hashlib.sha256(target.read_bytes()).hexdigest()
    metadata["artifact_path"] = str(target)
    with (folder / "metadata.json").open("x", encoding="utf-8") as f:
        json.dump(metadata, f, indent=2, default=str)
    return metadata


def verify_artifact(path, expected):
    return hashlib.sha256(Path(path).read_bytes()).hexdigest() == expected


def run_research(
    request,
    frame,
    champion,
    champion_family,
    champion_threshold,
    observed_at,
    output_root,
    *,
    historical_candidates=(),
    trust_historical=False,
):
    """Separate simulated decision stages; this function cannot change the active model."""
    root = Path(output_root) / ("adaptation-" + uuid.uuid4().hex)
    root.mkdir(parents=True, exist_ok=False)
    audit = root / "audit.jsonl"
    report = {
        "mode": "offline_research",
        "request": request_record(request),
        "lifecycle": [],
        "candidates": [],
        "recommendation": "champion retained",
    }

    def event(state, **detail):
        default_time = (
            report["lifecycle"][-1]["at"] if report["lifecycle"] else request.requested_at
        )
        row = {"state": state, "at": detail.pop("at", default_time), **detail}
        report["lifecycle"].append(row)
        append_audit(audit, row)

    def finish(state, reason=None):
        report["status"] = state
        report["reason"] = reason
        event(state, reason=reason)
        with (root / "report.json").open("x", encoding="utf-8") as f:
            json.dump(report, f, indent=2, default=str, allow_nan=False)
        return root, report

    event("requested")
    status, reason = validate_request(request)
    if reason:
        return finish(status, reason)
    if historical_candidates and (
        "historical_reuse" not in request.permitted_strategies or not trust_historical
    ):
        return finish(
            "authorisation required",
            "historical reuse and trusted artifact loading must be explicitly permitted",
        )
    if champion_family not in {"logistic", "forest"} or not hasattr(champion, "predict_proba"):
        return finish("incompatible model or data", "unsupported champion")
    if not 0 <= champion_threshold <= 1:
        return finish("incompatible model or data", "invalid champion threshold")
    estimator = getattr(champion, "named_steps", {}).get("model")
    expected = LogisticRegression if champion_family == "logistic" else RandomForestClassifier
    if not isinstance(estimator, expected):
        return finish("incompatible model or data", "declared family does not match champion")
    try:
        observed_at = timestamp(observed_at)
    except (ValueError, TypeError) as exc:
        return finish("incompatible model or data", str(exc))
    if observed_at < timestamp(request.fit_cutoff):
        return finish("awaiting training evidence", "fit cutoff has not arrived")
    event("eligibility assessment")
    try:
        fit, fit_details = partitions(frame, request, request.fit_cutoff)
    except (ValueError, TypeError, KeyError) as exc:
        return finish("incompatible model or data", str(exc))
    historical = fit["historical"]
    new = fit["adaptation"]
    import pandas as pd

    all_train = pd.concat([historical, new], ignore_index=True)
    if (
        not sufficient(all_train, request)
        or not sufficient(new, request)
        or any(
            fit_details[k]["maturity_status"] != "adequate" for k in ("historical", "adaptation")
        )
    ):
        report["partitions"] = fit_details
        return finish(
            "insufficient evidence",
            "eligible training labels, classes, or mature-cohort coverage insufficient",
        )
    if all_train[FEATURES].isna().any().any():
        return finish("data quality remediation required", "missing training features")
    baseline_hash = model_hash(champion)
    report["champion_before_sha256"] = baseline_hash
    report["feature_schema"] = {k: str(frame[k].dtype) for k in FEATURES}
    report["environment"] = environment_info()
    report["strategy_contracts"] = {
        name: CATALOG[name].metadata() for name in request.permitted_strategies
    }
    report["source_sha256"] = {
        str(p): hashlib.sha256(p.read_bytes()).hexdigest()
        for p in sorted(Path("src/darwin/adaptation").glob("*.py"))
    }
    report["partitions"] = fit_details
    candidates = []
    train_count = 0
    event("candidate training", at=request.requested_at)
    for strategy in request.permitted_strategies:
        if strategy == "none":
            continue
        if strategy == "historical_reuse" and historical_candidates:
            continue
        if strategy == "historical_reuse":
            report["candidates"].append(
                {
                    "strategy": strategy,
                    "status": "incompatible model or data",
                    "reason": "verified historical candidates require the memory research wrapper",
                }
            )
            continue
        if champion_family not in CATALOG[strategy].supported_champions:
            report["candidates"].append(
                {
                    "strategy": strategy,
                    "status": "incompatible model or data",
                    "reason": "unsupported champion family",
                }
            )
            continue
        if strategy in {"threshold", "sigmoid"}:
            candidates.append(
                {
                    "strategy": strategy,
                    "model": champion,
                    "training_seconds": 0.0,
                    "training_n": 0,
                    "updates": 0,
                    "family": champion_family,
                }
            )
            continue
        if train_count >= request.train_budget:
            report["candidates"].append(
                {"strategy": strategy, "status": "budget exceeded", "reason": "training budget"}
            )
            continue
        train_count += 1
        t = time.perf_counter()
        tracemalloc.start()
        try:
            training = all_train
            if strategy.startswith("recent"):
                training = all_train.tail(request.recent_count)
                if request.recent_hours is not None:
                    training = training[
                        training.timestamp
                        > timestamp(request.fit_cutoff) - pd.Timedelta(hours=request.recent_hours)
                    ]
            if not sufficient(training, request):
                raise ValueError("insufficient recent training evidence")
            update_info = None
            if strategy == "incremental_sgd":
                if not sufficient(historical, request):
                    raise ValueError("insufficient initial SGD evidence")
                inc_base, model, update_info = incremental_candidate(historical, new, request.seed)
                candidates.append(
                    {
                        "strategy": "incremental_baseline",
                        "model": inc_base,
                        "family": "sgd",
                        "training_n": len(historical),
                        "training_seconds": update_info["initial_training_seconds"],
                        "updates": 0,
                    }
                )
                family = "sgd"
            else:
                family = "forest" if strategy.endswith("forest") else "logistic"
                if strategy.startswith("full_") or strategy.startswith("recent_"):
                    if family != champion_family:
                        raise ValueError("same-family strategy incompatible with champion")
                model = train_model(family, training, request.seed)
            _, peak = tracemalloc.get_traced_memory()
            candidates.append(
                {
                    "strategy": strategy,
                    "model": model,
                    "family": family,
                    "training_n": len(training),
                    "training_seconds": time.perf_counter() - t,
                    "updates": update_info["update_batches"] if update_info else 0,
                    "update_info": update_info,
                    "peak_python_bytes": peak,
                    "training_sha256": dataset_hash(training),
                }
            )
        except Exception as exc:
            report["candidates"].append(
                {
                    "strategy": strategy,
                    "status": "incompatible model or data"
                    if "incompatible" in str(exc)
                    else "failed execution",
                    "reason": str(exc),
                    "training_seconds": time.perf_counter() - t,
                    "peak_python_bytes": tracemalloc.get_traced_memory()[1],
                }
            )
        finally:
            tracemalloc.stop()
    # Recheck lineage inside the shared engine; an authorized direct caller cannot
    # bypass artifact/time/schema checks by passing an arbitrary in-memory object.
    verified_historical = []
    for candidate in historical_candidates:
        try:
            meta = candidate["historical_metadata"]
            path = candidate["historical_artifact_path"]
            digest = meta["artifact_sha256"]
            if candidate.get("strategy") != "historical_reuse":
                raise ValueError("invalid historical strategy")
            if timestamp(meta["available_at"]) >= timestamp(request.requested_at):
                raise ValueError("historical artifact not yet available")
            if (
                meta["family"] != champion_family
                or meta["feature_schema"] != report["feature_schema"]
                or meta["preprocessing"] != "median imputation, standard scaling, one-hot encoding"
                or meta["calibration"] != "none"
                or meta["threshold"] != candidate["threshold"]
                or not 0 <= candidate["threshold"] <= 1
            ):
                raise ValueError("historical artifact metadata incompatible")
            raw = Path(path).read_bytes()
            if hashlib.sha256(raw).hexdigest() != digest:
                raise ValueError("historical artifact checksum mismatch")
            started = time.perf_counter()
            candidate = dict(candidate)
            candidate["model"] = joblib.load(io.BytesIO(raw))
            candidate["loading_seconds"] = (
                candidate.get("loading_seconds", 0) + time.perf_counter() - started
            )
            if not hasattr(candidate["model"], "predict_proba"):
                raise ValueError("historical model lacks predict_proba")
            verified_historical.append(candidate)
        except (ValueError, KeyError, OSError, TypeError) as exc:
            report["candidates"].append(
                {
                    "strategy": "historical_reuse",
                    "status": "incompatible model or data",
                    "reason": str(exc),
                }
            )
    candidates = verified_historical + candidates
    if timestamp(observed_at) < timestamp(request.calibration_cutoff):
        return finish("awaiting calibration evidence", "calibration cutoff has not arrived")
    try:
        cal, cal_details = partitions(frame, request, request.calibration_cutoff)
    except (ValueError, TypeError, KeyError) as exc:
        return finish("incompatible model or data", str(exc))
    report["partitions"] = cal_details
    event("calibration", at=request.calibration_cutoff)
    for c in candidates:
        if c["strategy"] != "sigmoid":
            continue
        if (
            not sufficient(cal["calibration"], request)
            or cal_details["calibration"]["maturity_status"] != "adequate"
        ):
            c["failure"] = "insufficient calibration evidence"
            continue
        try:
            t = time.perf_counter()
            raw = c["model"].predict_proba(cal["calibration"][FEATURES])[:, 1]
            fitted = LogisticRegression(random_state=request.seed).fit(
                logit(np.clip(raw, 1e-6, 1 - 1e-6)).reshape(-1, 1), cal["calibration"].fraud
            )
            c["model"] = SigmoidCandidate(c["model"], fitted)
            c["calibration_seconds"] = time.perf_counter() - t
        except Exception as exc:
            c["failure"] = str(exc)
    if timestamp(observed_at) < timestamp(request.threshold_cutoff):
        return finish("awaiting threshold evidence", "threshold cutoff has not arrived")
    try:
        val, val_details = partitions(frame, request, request.threshold_cutoff)
    except (ValueError, TypeError, KeyError) as exc:
        return finish("incompatible model or data", str(exc))
    report["partitions"] = val_details
    event("threshold selection", at=request.threshold_cutoff)
    for c in candidates:
        c["threshold"] = c.get("threshold", champion_threshold)
        if c["strategy"] not in {"threshold", "sigmoid"}:
            continue
        if c.get("failure"):
            continue
        if (
            not sufficient(val["threshold"], request)
            or val_details["threshold"]["maturity_status"] != "adequate"
        ):
            c["failure"] = "insufficient threshold evidence"
            continue
        selection = select_threshold(
            val["threshold"].fraud,
            c["model"].predict_proba(val["threshold"][FEATURES])[:, 1],
            objective=request.threshold_objective,
            constraint=request.threshold_constraint,
            false_positive_cost=request.false_positive_cost,
            false_negative_cost=request.false_negative_cost,
            minimum_total=request.min_total,
            minimum_positive=request.min_positive,
            minimum_negative=request.min_negative,
        )
        c["threshold_selection"] = selection
        if selection["status"] != "selected":
            c["failure"] = "threshold selection failed"
        else:
            c["threshold"] = selection["threshold"]
    if timestamp(observed_at) < timestamp(request.comparison_cutoff):
        return finish("deferred until labels arrive", "comparison cutoff has not arrived")
    try:
        data, details = partitions(frame, request, request.comparison_cutoff)
    except (ValueError, TypeError, KeyError) as exc:
        return finish("incompatible model or data", str(exc))
    report["partitions"] = details
    comparison = data["comparison"]
    if (
        not sufficient(comparison, request)
        or details["comparison"]["maturity_status"] != "adequate"
    ):
        return finish(
            "insufficient evidence",
            "comparison labels, classes, or mature-cohort coverage insufficient",
        )
    if comparison[FEATURES].isna().any().any():
        return finish("data quality remediation required", "missing comparison features")
    event("candidate evaluation", at=request.comparison_cutoff)
    prevalence = float(all_train.fraud.mean())
    base = score(champion, comparison, champion_threshold, request, prevalence)
    report["champion_metrics"] = base
    report["comparison_ids_sha256"] = dataset_hash(comparison[["transaction_id"]])
    objective = request.objective
    higher = objective != "brier"
    base_value = base[objective]
    eligible = []
    evaluated = 1
    for c in candidates:
        entry = {k: v for k, v in c.items() if k != "model"}
        entry["candidate_id"] = uuid.uuid4().hex
        entry["parent_champion_id"] = request.champion_id
        if c.get("failure"):
            entry.update(status="insufficient evidence", reason=c["failure"])
            report["candidates"].append(entry)
            continue
        if evaluated >= request.evaluation_budget:
            entry.update(status="budget exceeded", reason="evaluation budget")
            report["candidates"].append(entry)
            continue
        evaluated += 1
        try:
            t = time.perf_counter()
            m = score(c["model"], comparison, c["threshold"], request, prevalence)
            entry["evaluation_seconds"] = time.perf_counter() - t
            entry["metrics"] = m
            value = m[objective]
            delta = (value - base_value) if higher else (base_value - value)
            entry["primary_improvement"] = float(delta)
            entry["brier_difference_from_champion"] = float(m["brier"] - base["brier"])
            entry["comparison_ids_sha256"] = report["comparison_ids_sha256"]
            secondary_ok = (
                m["f1"] is not None
                and base["f1"] is not None
                and m["f1"] >= base["f1"] - request.max_f1_degradation
            )
            within_time = c["training_seconds"] <= request.max_training_seconds
            entry["status"] = (
                "recommended for future review"
                if delta >= request.min_improvement and secondary_ok and within_time
                else "rejected"
            )
            entry["secondary_f1_passed"] = secondary_ok
            entry["training_time_budget_passed"] = within_time
            failures = []
            if delta < request.min_improvement:
                failures.append("primary improvement below minimum")
            if not secondary_ok:
                failures.append("secondary F1 degradation exceeds limit or unavailable")
            if not within_time:
                failures.append("training time budget exceeded")
                entry["status"] = "budget exceeded"
            entry["reason"] = "; ".join(failures) if failures else None
            estimator = getattr(c["model"], "named_steps", {}).get("model")
            entry["model_configuration"] = {
                "class": type(c["model"]).__name__,
                "estimator": type(estimator).__name__ if estimator is not None else None,
                "parameters": estimator.get_params(deep=False) if estimator is not None else {},
            }
            entry["feature_schema"] = report["feature_schema"]
            entry["source_sha256"] = report["source_sha256"]
            entry["environment"] = report["environment"]
            entry["data_boundaries"] = report["partitions"]
            entry["preprocessing"] = "median imputation, standard scaling, one-hot encoding"
            entry["seed"] = request.seed
            entry["threshold"] = c["threshold"]
            entry["model_sha256"] = model_hash(c["model"])
            if c["strategy"] == "incremental_baseline":
                entry["status"] = "reference baseline"
                entry["reason"] = "initial incremental comparator"
            else:
                entry.update(persist_candidate(root / "candidates", c["model"], entry.copy()))
            if entry["status"] == "recommended for future review":
                eligible.append(entry)
        except Exception as exc:
            entry.update(status="failed execution", reason=str(exc))
        report["candidates"].append(entry)
    if eligible:
        best = sorted(
            eligible,
            key=lambda x: (
                -(x["primary_improvement"] - request.compute_weight * x["training_n"] / 1000),
                x["strategy"],
                x["candidate_id"],
            ),
        )[0]
        report["recommendation"] = {
            "status": "recommended for future review",
            "candidate_id": best["candidate_id"],
            "strategy": best["strategy"],
        }
    report["champion_after_sha256"] = model_hash(champion)
    report["champion_unchanged"] = report["champion_after_sha256"] == baseline_hash
    report["candidate_evaluations"] = evaluated
    if not report["champion_unchanged"]:
        return finish("failed execution", "champion mutation detected")
    report["outcome_record"] = {
        "before_adaptation": {
            "evidence": request.evidence,
            "observable_evidence_sha256": hashlib.sha256(
                json.dumps(request.evidence, sort_keys=True, default=str).encode()
            ).hexdigest(),
            "request_id": request.request_id,
            "champion_id": request.champion_id,
            "fit_cutoff": request.fit_cutoff,
        },
        "after_adaptation": {
            "comparison_cutoff": request.comparison_cutoff,
            "champion_metrics": base,
            "candidates": report["candidates"],
            "recommendation": report["recommendation"],
        },
    }
    event("recommendation generated", at=request.comparison_cutoff)
    return finish("completed")
