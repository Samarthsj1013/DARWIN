"""Structured local explanation commands using verified registry artifacts."""

import argparse
import json
from pathlib import Path

import pandas as pd

from darwin.adaptation.contracts import timestamp
from darwin.explainability.evidence import explain_evidence
from darwin.explainability.prediction import (
    Reference,
    _pipeline,
    explain,
    global_summary,
    prepare_reference,
)
from darwin.registry.store import Registry


def main():
    parser = argparse.ArgumentParser()
    commands = parser.add_subparsers(dest="command", required=True)
    for name in ("prediction", "global"):
        p = commands.add_parser(name)
        p.add_argument("--database", required=True)
        p.add_argument("--artifact-root", required=True)
        p.add_argument("--model", required=True)
        p.add_argument("--reference", required=True)
        p.add_argument("--reference-id", required=True)
        p.add_argument("--cutoff", required=True)
        p.add_argument("--observations", required=True)
        p.add_argument("--at", required=True)
        p.add_argument("--sample-size", type=int, default=32)
        p.add_argument("--limit", type=int, default=25)
        p.add_argument("--seed", type=int, default=42)
        p.add_argument("--trust-artifact", action="store_true")
        p.add_argument("--include-values", action="store_true")
        p.add_argument("--output", required=True)
    p = commands.add_parser("evidence")
    p.add_argument("kind", choices=("drift", "adaptation", "memory", "candidate", "lifecycle"))
    p.add_argument("--input", required=True)
    p.add_argument("--cutoff", required=True)
    p.add_argument("--model")
    p.add_argument("--subject")
    p.add_argument("--output", required=True)
    args = parser.parse_args()
    if args.command == "evidence":
        source = json.loads(Path(args.input).read_text(encoding="utf-8"))
        result = explain_evidence(
            args.kind, source, args.cutoff, model_id=args.model, subject_id=args.subject
        ).model_dump()
    else:
        if args.limit < 1:
            raise ValueError("limit must be positive")
        registry = Registry(args.database, args.artifact_root)
        try:
            model_info = registry.model(args.model)
            if model_info["state"] in {"quarantined", "archived", "rejected"}:
                raise ValueError("model lifecycle state is not eligible for explanation")
            model = registry.load_trusted(args.model, trust=args.trust_artifact)
            _, _, features = _pipeline(model)
            registered_schema = model_info["metadata"]["feature_schema"]
            if isinstance(registered_schema, dict):
                compatible = set(registered_schema) == set(features)
            else:
                compatible = registered_schema == features
            if not compatible:
                raise ValueError("registered feature schema does not match fitted model")
            background, info = prepare_reference(
                pd.read_csv(args.reference),
                features,
                Reference(
                    args.reference_id,
                    args.cutoff,
                    args.at,
                    model_info["metadata"]["training_cutoff"],
                    args.sample_size,
                    args.seed,
                    model_info["metadata"].get("model_available_at"),
                ),
            )
            rows = pd.read_csv(args.observations).head(args.limit)
            if rows.empty or "timestamp" not in rows or "transaction_id" not in rows:
                raise ValueError("timestamped, identified observations required")
            if any(timestamp(value) > timestamp(args.at) for value in rows.timestamp):
                raise ValueError("observation follows explanation cutoff")
            records = [
                explain(
                    model,
                    row,
                    background,
                    info,
                    model_id=args.model,
                    observation_id=str(row.transaction_id),
                    at=str(row.timestamp),
                    threshold=model_info["metadata"]["threshold"],
                    include_values=args.include_values,
                )
                for _, row in rows.iterrows()
            ]
            result = records[0] if args.command == "prediction" else global_summary(records)
        finally:
            registry.close()
    with Path(args.output).open("x", encoding="utf-8") as output:
        json.dump(result, output, indent=2, allow_nan=False)
    print(json.dumps({"output": args.output, "type": result["type"]}))


if __name__ == "__main__":
    main()
