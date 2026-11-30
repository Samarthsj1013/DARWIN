"""Command line interface for local baseline experiments."""

import argparse
import json
from pathlib import Path

import joblib

from darwin.baseline import experiment, metrics
from darwin.data import CATEGORICAL, NUMERIC, ULB_FEATURES, generate, read_csv, validate


def main():
    parser = argparse.ArgumentParser(prog="python -m darwin.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    gen = sub.add_parser("generate")
    gen.add_argument("output")
    gen.add_argument("--size", type=int, default=20000)
    gen.add_argument("--prevalence", type=float, default=0.05)
    gen.add_argument("--seed", type=int, default=42)
    gen.add_argument("--delay-hours", type=float, default=12)
    gen.add_argument(
        "--signal", choices=["legacy", "weak", "moderate", "strong"], default="moderate"
    )
    gen.add_argument("--interval-minutes", type=float, default=1.0)
    for cmd in ("validate", "train", "run", "evaluate"):
        p = sub.add_parser(cmd)
        p.add_argument("csv")
        p.add_argument("--kind", choices=["synthetic", "ulb"], default="synthetic")
        p.add_argument("--delay-hours", type=float, default=0)
        if cmd in ("train", "run"):
            p.add_argument("--output", default="artifacts/outputs")
            p.add_argument("--seed", type=int, default=42)
            p.add_argument("--train-fraction", type=float, default=0.6)
            p.add_argument("--validation-fraction", type=float, default=0.2)
            p.add_argument("--threshold", type=float)
            p.add_argument("--threshold-policy", help="JSON file for evidence limits and objective")
            p.add_argument("--model-params", help="JSON file mapping model names to parameters")
        if cmd == "evaluate":
            p.add_argument("artifact")
            p.add_argument("--threshold", type=float, default=0.5)
            p.add_argument("--trust-artifact", action="store_true")
    summary = sub.add_parser("summary")
    summary.add_argument("report")
    args = parser.parse_args()
    if args.command == "generate":
        path = Path(args.output)
        path.parent.mkdir(parents=True, exist_ok=True)
        frame = generate(
            args.size,
            args.prevalence,
            args.seed,
            args.delay_hours,
            args.signal,
            args.interval_minutes,
        )
        with path.open("x", encoding="utf-8", newline="") as stream:
            frame.to_csv(stream, index=False)
        print(path)
        return
    if args.command == "summary":
        print(Path(args.report).read_text(encoding="utf-8"))
        return
    df = read_csv(args.csv, args.kind, args.delay_hours)
    if args.command == "validate":
        print(json.dumps(validate(df, args.kind)))
        return
    if args.command in ("run", "train"):
        path, _ = experiment(
            df,
            args.kind,
            args.output,
            args.seed,
            {
                "source": str(args.csv),
                "label_delay_hours_assumed": args.delay_hours
                if args.kind == "ulb"
                else "in dataset",
            },
            model_params=json.loads(Path(args.model_params).read_text(encoding="utf-8"))
            if args.model_params
            else None,
            train_fraction=args.train_fraction,
            validation_fraction=args.validation_fraction,
            fixed_threshold=args.threshold,
            threshold_policy=json.loads(Path(args.threshold_policy).read_text(encoding="utf-8"))
            if args.threshold_policy
            else None,
        )
        print(path)
        return
    if not args.trust_artifact:
        parser.error(
            "loading joblib executes code: pass --trust-artifact only for a trusted local artifact"
        )
    if not 0 <= args.threshold <= 1:
        parser.error("threshold must be between 0 and 1")
    validate(df, args.kind)
    features = NUMERIC + CATEGORICAL if args.kind == "synthetic" else ULB_FEATURES
    model = joblib.load(args.artifact)
    print(
        json.dumps(
            metrics(df.fraud, model.predict_proba(df[features])[:, 1], args.threshold), indent=2
        )
    )


if __name__ == "__main__":
    main()
