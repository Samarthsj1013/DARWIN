"""Negative-memory behavior study on explicitly synthetic, controlled fixtures."""

import argparse
import csv
import hashlib
import json
import uuid
from dataclasses import replace
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from darwin.adaptation.contracts import Request
from darwin.data import generate
from darwin.memory.fingerprint import fingerprint
from darwin.memory.retrieval import RetrievalPolicy, rank, retrieve
from darwin.memory.reuse import load_candidate
from darwin.memory.store import MemoryStore


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--seed", type=int, required=True)
    p.add_argument("--output", default="artifacts/outputs")
    args = p.parse_args()
    paths = sorted(Path("src/darwin").rglob("*.py")) + [
        Path("scripts/phase6_negative.py"),
        Path("requirements-lock.txt"),
    ]

    def digest():
        return {str(f): hashlib.sha256(f.read_bytes()).hexdigest() for f in paths}

    before = digest()
    root = Path(args.output) / ("p6n-" + uuid.uuid4().hex[:12])
    root.mkdir(parents=True, exist_ok=False)
    frame = generate(1200, 0.05, args.seed, 1)
    fp = fingerprint(frame, "2020-01-01T08:00Z", "logistic")
    request = Request(
        champion_id="frozen",
        operator="research operator",
        authorization_reason="negative-memory fixtures",
        trigger_source="operator",
        mode="offline_research",
        historical_end="2020-01-01T01:00Z",
        fit_cutoff="2020-01-01T02:00Z",
        requested_at="2020-01-01T02:00Z",
        calibration_cutoff="2020-01-01T03:00Z",
        threshold_cutoff="2020-01-01T04:00Z",
        comparison_cutoff="2020-01-01T05:00Z",
        permitted_strategies=("none", "full_logistic", "recent_logistic"),
    )
    policy = RetrievalPolicy(scales=dict.fromkeys(fp.values, 1.0))
    store = MemoryStore(root / "memory.sqlite")
    results = []

    def add(case, ident, improvement, *, n=500, positive=20, available="2020-01-03T00:00Z"):
        store.add_experience(
            ident,
            case,
            "2020-01-02T00:00Z",
            "2020-01-02T00:00Z",
            fp.cutoff,
            fp.record(),
            {"strategy": "recent_logistic"},
        )
        store.add_outcome(
            "o-" + ident,
            ident,
            "comparison",
            available,
            available,
            {"n": n, "positive": positive, "negative": n - positive, "improvement": improvement},
        )

    def evaluate(case, current=fp, cutoff="2020-01-04T00:00Z"):
        found = retrieve(store, case, cutoff, current, policy)
        at = pd.Timestamp(cutoff)
        timed_request = replace(
            request,
            historical_end=(at - pd.Timedelta(hours=1)).isoformat(),
            fit_cutoff=at.isoformat(),
            requested_at=at.isoformat(),
            calibration_cutoff=(at + pd.Timedelta(hours=1)).isoformat(),
            threshold_cutoff=(at + pd.Timedelta(hours=2)).isoformat(),
            comparison_cutoff=(at + pd.Timedelta(hours=3)).isoformat(),
        )
        ranked = rank(timed_request, found, ["full_logistic", "recent_logistic"], 1, policy)
        return {
            "accepted": len(found["accepted"]),
            "reasons": [x["reason"] for x in found["rejected"]],
            "status": ranked["status"],
            "reason": ranked["reason"],
            "order": ranked["order"],
        }

    results.append({"case": "empty", "observed": evaluate("empty")})
    add("conflict", "positive", 0.05)
    add("conflict", "negative", -0.05)
    results.append({"case": "conflicting synthetic outcomes", "observed": evaluate("conflict")})
    add("negative", "neg", -0.05)
    results.append({"case": "negative synthetic outcome", "observed": evaluate("negative")})
    add("sparse", "weak", 0.05, n=20, positive=1)
    results.append({"case": "sparse evidence", "observed": evaluate("sparse")})
    add("stale", "old", 0.05)
    results.append({"case": "stale", "observed": evaluate("stale", cutoff="2021-01-04T00:00Z")})
    add("future", "future", 0.05, available="2020-01-10T00:00Z")
    results.append({"case": "future outcome", "observed": evaluate("future")})
    add("incompatible", "family", 0.05)
    results.append(
        {
            "case": "incompatible family",
            "observed": evaluate("incompatible", replace(fp, family="forest")),
        }
    )
    add("missing", "incomplete", 0.05)
    results.append(
        {
            "case": "missing fingerprint",
            "observed": evaluate("missing", replace(fp, values=dict.fromkeys(fp.values))),
        }
    )
    changed = frame.copy()
    changed["hidden_regime"] = np.arange(len(changed))
    changed.loc[changed.timestamp > pd.Timestamp(fp.cutoff), "fraud"] = 1
    results.append(
        {
            "case": "hidden regime and future mutation",
            "observed": {
                "fingerprint_unchanged": fingerprint(changed, fp.cutoff, "logistic") == fp
            },
        }
    )
    delayed = generate(1200, 0.05, args.seed, 12)
    results.append(
        {
            "case": "delayed labels",
            "observed": {
                "mature_label_coverage": fingerprint(delayed, fp.cutoff, "logistic").values[
                    "label.coverage"
                ]
            },
        }
    )
    selected = frame.copy()
    selected.loc[selected.channel == "online", "label_available_at"] = pd.NaT
    results.append(
        {
            "case": "selective labels",
            "observed": {
                "mature_label_coverage": fingerprint(selected, fp.cutoff, "logistic").values[
                    "label.coverage"
                ]
            },
        }
    )
    good = root / "good.joblib"
    joblib.dump({"research_fixture": True}, good)
    bad = root / "corrupt.joblib"
    bad.write_bytes(b"corrupted research fixture")
    metadata = {
        "available_at": "2020-01-01T00:00Z",
        "family": "logistic",
        "feature_schema": ["x"],
        "preprocessing": "fixture",
        "calibration": "none",
        "threshold": 0.5,
        "artifact_sha256": hashlib.sha256(good.read_bytes()).hexdigest(),
    }
    expected = {
        k: metadata[k]
        for k in ("family", "feature_schema", "preprocessing", "calibration", "threshold")
    }
    for name, path, compatibility in [
        ("corrupt artifact", bad, expected),
        ("incompatible schema", good, {**expected, "feature_schema": ["y"]}),
    ]:
        try:
            load_candidate(path, metadata, compatibility, "2020-01-04T00:00Z", trust=True)
            observed = "unexpectedly accepted"
        except ValueError as exc:
            observed = str(exc)
        results.append({"case": name, "observed": observed})
    store.close()
    after = digest()
    manifest = {
        "seed": args.seed,
        "note": (
            "controlled synthetic outcome fixtures; behavior checks, "
            "not real observed fraud performance"
        ),
        "source_before": before,
        "source_after": after,
        "lineage_valid": before == after,
    }
    (root / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    (root / "results.json").write_text(json.dumps(results, indent=2), encoding="utf-8")
    with (root / "summary.csv").open("x", encoding="utf-8", newline="") as out:
        writer = csv.DictWriter(out, fieldnames=["case", "observed"])
        writer.writeheader()
        writer.writerows(
            {"case": r["case"], "observed": json.dumps(r["observed"], sort_keys=True)}
            for r in results
        )
    print("RESULT", root, "LINEAGE_VALID", manifest["lineage_valid"])
    if not manifest["lineage_valid"]:
        raise RuntimeError("source changed")


if __name__ == "__main__":
    main()
