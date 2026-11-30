"""Explicit local CLI for offline research; joblib loading requires trust."""

import argparse
import csv
import json
from pathlib import Path

import joblib

from darwin.adaptation.contracts import Request, append_audit, request_record, validate_request
from darwin.adaptation.engine import run_research
from darwin.data import read_csv


def main():
    parser = argparse.ArgumentParser(prog="python -m darwin.adaptation.cli")
    sub = parser.add_subparsers(dest="command", required=True)
    create = sub.add_parser("request")
    create.add_argument("spec")
    create.add_argument("output")
    create.add_argument("--audit", default="artifacts/outputs/adaptation-request-audit.jsonl")
    run = sub.add_parser("run")
    run.add_argument("request")
    run.add_argument("csv")
    run.add_argument("champion")
    run.add_argument("--family", choices=["logistic", "forest"], required=True)
    run.add_argument("--threshold", type=float, required=True)
    run.add_argument("--observed-at", required=True)
    run.add_argument("--output", default="artifacts/outputs")
    run.add_argument("--trust-artifact", action="store_true")
    show = sub.add_parser("inspect")
    show.add_argument("report")
    export = sub.add_parser("export")
    export.add_argument("report")
    export.add_argument("output")
    args = parser.parse_args()
    if args.command == "request":
        try:
            raw = json.loads(Path(args.spec).read_text(encoding="utf-8-sig"))
            request = Request(**raw)
            status, reason = validate_request(request)
        except (ValueError, TypeError, KeyError) as exc:
            append_audit(
                args.audit,
                {"status": "invalid request", "reason": str(exc), "spec_path": args.spec},
            )
            raise SystemExit(f"invalid request: {exc}") from exc
        append_audit(
            args.audit, {"request": request_record(request), "status": status, "reason": reason}
        )
        if reason:
            raise SystemExit(f"{status}: {reason}")
        target = Path(args.output)
        target.parent.mkdir(parents=True, exist_ok=True)
        with target.open("x", encoding="utf-8") as f:
            json.dump(request_record(request), f, indent=2)
        print(target)
        return
    if args.command == "inspect":
        print(Path(args.report).read_text(encoding="utf-8"))
        return
    if args.command == "export":
        report = json.loads(Path(args.report).read_text(encoding="utf-8"))
        with Path(args.output).open("x", encoding="utf-8", newline="") as f:
            fields = [
                "candidate_id",
                "strategy",
                "family",
                "status",
                "reason",
                "primary_improvement",
                "training_seconds",
                "evaluation_seconds",
            ]
            w = csv.DictWriter(f, fieldnames=fields, extrasaction="ignore")
            w.writeheader()
            w.writerows(report["candidates"])
        print(args.output)
        return
    if not args.trust_artifact:
        parser.error("joblib executes code; pass --trust-artifact only for a trusted local model")
    request = Request(**json.loads(Path(args.request).read_text(encoding="utf-8-sig")))
    frame = read_csv(args.csv, "synthetic")
    champion = joblib.load(args.champion)
    root, report = run_research(
        request, frame, champion, args.family, args.threshold, args.observed_at, args.output
    )
    print(
        json.dumps(
            {
                "directory": str(root),
                "status": report["status"],
                "recommendation": report["recommendation"],
            }
        )
    )


if __name__ == "__main__":
    main()
