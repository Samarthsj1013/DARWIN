"""Bounded synthetic research explanations using prior baseline artifacts."""

import hashlib
import json
import platform
import time
import uuid
from pathlib import Path

import joblib
import pandas as pd
from scipy.stats import spearmanr

from darwin.adaptation.engine import incremental_candidate
from darwin.data import CATEGORICAL, NUMERIC
from darwin.detectors import Numerical
from darwin.diagnosis import diagnose
from darwin.explainability.evidence import explain_evidence
from darwin.explainability.prediction import Reference, explain, global_summary, prepare_reference
from darwin.registry.store import Registry
from darwin.scenarios import Scenario, make_scenario


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    output = Path("artifacts/outputs") / ("phase8-" + uuid.uuid4().hex[:12])
    output.mkdir(parents=True, exist_ok=False)
    sources = [
        Path("scripts/phase8_explainability.py"),
        *Path("src/darwin/explainability").glob("*.py"),
    ]
    before = {str(path): sha(path) for path in sources}
    (output / "started.json").write_text(json.dumps({"source_sha256": before}), encoding="utf-8")
    baseline = Path("artifacts/outputs/7abf4222830c48d0afa8f148c07977cc")
    artifacts = {family: baseline / f"{family}.joblib" for family in ("logistic", "forest")}
    artifact_before = {name: sha(path) for name, path in artifacts.items()}
    frame = pd.read_csv("data/synthetic/seed42.csv")
    frame["timestamp"] = pd.to_datetime(frame.timestamp, utc=True)
    frame["label_available_at"] = pd.to_datetime(frame.label_available_at, utc=True)
    train_cutoff = pd.Timestamp("2020-01-03T01:59:00Z")
    available = frame[
        (frame.timestamp <= train_cutoff) & (frame.label_available_at <= train_cutoff)
    ]
    _, sgd, _ = incremental_candidate(available.iloc[:1500], available.iloc[1500:], 878)
    artifacts["sgd"] = output / "sgd.joblib"
    joblib.dump(sgd, artifacts["sgd"])
    registry = Registry(output / "registry.sqlite", Path("artifacts/outputs"))
    features = NUMERIC + CATEGORICAL
    metadata = {
        "family": "logistic",
        "feature_schema": features,
        "preprocessing": "fitted baseline pipeline",
        "calibration": "none",
        "threshold": 0.5,
        "training_cutoff": train_cutoff.isoformat(),
        "model_available_at": (train_cutoff + pd.Timedelta(minutes=1)).isoformat(),
    }
    timings = {}
    reports = {}
    start = time.perf_counter()
    reference, ref_info = prepare_reference(
        frame.iloc[:500],
        features,
        Reference(
            "seed42-first-500",
            frame.timestamp.iloc[499].isoformat(),
            frame.timestamp.iloc[4000].isoformat(),
            train_cutoff.isoformat(),
            16,
            878,
            (train_cutoff + pd.Timedelta(minutes=1)).isoformat(),
        ),
    )
    timings["reference_seconds"] = time.perf_counter() - start
    row = frame.iloc[4000]
    for family, artifact in artifacts.items():
        registry.register(family, artifact, {**metadata, "family": family})
        start = time.perf_counter()
        model = registry.load_trusted(family, trust=True)
        timings[family + "_load_seconds"] = time.perf_counter() - start
        start = time.perf_counter()
        local = explain(
            model,
            row,
            reference,
            ref_info,
            model_id=family,
            observation_id=str(row.transaction_id),
            at=row.timestamp.isoformat(),
        )
        timings[family + "_local_seconds"] = time.perf_counter() - start
        repeated = explain(
            model,
            row,
            reference,
            ref_info,
            model_id=family,
            observation_id=str(row.transaction_id),
            at=row.timestamp.isoformat(),
        )
        reports[family] = {
            "record": local,
            "reproducible": {k: v for k, v in local.items() if k != "created_at"}
            == {k: v for k, v in repeated.items() if k != "created_at"},
        }
        if family == "logistic":
            logistic = model
    start = time.perf_counter()
    batch = [
        explain(
            logistic,
            row,
            reference,
            ref_info,
            model_id="logistic",
            observation_id=str(row.transaction_id),
            at=row.timestamp.isoformat(),
        )
        for _, row in frame.iloc[4000:4010].iterrows()
    ]
    timings["batch_10_seconds"] = time.perf_counter() - start
    start = time.perf_counter()
    overall = global_summary(batch)
    timings["global_seconds"] = time.perf_counter() - start
    detector = Numerical("amount", minimum=20).fit(frame.amount.iloc[:200])
    scenario_results = {}
    for pattern, mechanism in (
        ("stationary", "none"),
        ("sudden", "covariate"),
        ("sudden", "concept"),
        ("recurring", "covariate"),
        ("sudden", "combined"),
    ):
        name = pattern + "-" + mechanism
        scenario, _ = make_scenario(
            Scenario(
                name=name,
                pattern=pattern,
                mechanism=mechanism,
                seed=878,
                train_size=500,
                validation_size=100,
                evaluation_size=200,
                onset=50,
                recurrence=50,
            )
        )
        scenario["timestamp"] += pd.Timedelta(days=10)
        window = scenario.iloc[750:760]
        records = [
            explain(
                logistic,
                row,
                reference,
                ref_info,
                model_id="logistic",
                observation_id=str(row.transaction_id),
                at=row.timestamp.isoformat(),
            )
            for _, row in window.iterrows()
        ]
        summary = global_summary(records)
        evidence = detector.evaluate(scenario.amount.iloc[700:800])
        evidence = (
            [e.record() for e in evidence] if isinstance(evidence, list) else [evidence.record()]
        )
        diagnosis = diagnose(evidence)
        reference_mean = float(frame.amount.iloc[:200].mean())
        current_mean = float(scenario.amount.iloc[700:800].mean())
        direction = (
            "increased"
            if current_mean > reference_mean
            else "decreased"
            if current_mean < reference_mean
            else "unchanged"
        )
        explanations = [
            explain_evidence(
                "drift",
                {
                    **item,
                    "direction": direction,
                    "reference_mean": reference_mean,
                    "current_mean": current_mean,
                },
                scenario.timestamp.iloc[799].isoformat(),
            ).model_dump()
            for item in evidence
        ]
        scenario_results[name] = {
            "ranking": summary["ranking"],
            "diagnosis": diagnosis,
            "detector_evidence": evidence,
            "explanations": explanations,
        }
    reference_rank = {
        item["feature"]: rank
        for rank, item in enumerate(scenario_results["stationary-none"]["ranking"])
    }
    for result in scenario_results.values():
        ranks = {item["feature"]: rank for rank, item in enumerate(result["ranking"])}
        result["spearman_rank_vs_stationary"] = float(
            spearmanr([reference_rank[k] for k in features], [ranks[k] for k in features]).statistic
        )
    start = time.perf_counter()
    observation = explain_evidence(
        "drift",
        {
            "classification": diagnose([])["classification"],
            "reason": "no mature performance evidence",
        },
        row.timestamp.isoformat(),
    )
    timings["decision_seconds"] = time.perf_counter() - start
    registry.close()
    report = {
        "source_before_sha256": before,
        "source_after_sha256": {str(path): sha(path) for path in sources},
        "baseline_artifact_before": artifact_before,
        "baseline_artifact_after": {name: sha(artifacts[name]) for name in artifact_before},
        "environment": platform.platform(),
        "python": platform.python_version(),
        "reports": reports,
        "global": overall,
        "scenarios": scenario_results,
        "decision": observation.model_dump(),
        "timings": timings,
        "limitations": [
            "Synthetic data and local research artifacts only.",
            "Model availability one minute after training is a simulation assumption, "
            "not historical deployment evidence.",
            "No real fraud, causal or production reliability claims.",
        ],
    }
    with (output / "manifest.json").open("x", encoding="utf-8") as target:
        json.dump(report, target, indent=2, allow_nan=False)
    print(str(output))


if __name__ == "__main__":
    main()
