"""Inspect local research memory and generate observable fingerprints."""

import argparse
import csv
import json
import subprocess
import sys
from pathlib import Path

import pandas as pd

from darwin.memory.fingerprint import fingerprint
from darwin.memory.store import MemoryStore


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    make = sub.add_parser("fingerprint")
    make.add_argument("csv")
    make.add_argument("--cutoff", required=True)
    make.add_argument("--family", required=True)
    make.add_argument("--output", required=True)
    inspect = sub.add_parser("inspect")
    inspect.add_argument("database")
    inspect.add_argument("--stream", required=True)
    inspect.add_argument("--as-of", required=True)
    export = sub.add_parser("export")
    export.add_argument("database")
    export.add_argument("--stream", required=True)
    export.add_argument("--as-of", required=True)
    export.add_argument("--output", required=True)
    retrieval = sub.add_parser("retrieve")
    retrieval.add_argument("database")
    retrieval.add_argument("fingerprint")
    retrieval.add_argument("scales")
    retrieval.add_argument("--stream", required=True)
    retrieval.add_argument("--as-of", required=True)
    ranking = sub.add_parser("rank")
    ranking.add_argument("database")
    ranking.add_argument("fingerprint")
    ranking.add_argument("scales")
    ranking.add_argument("request")
    ranking.add_argument("--stream", required=True)
    ranking.add_argument("--budget", type=int, required=True)
    experiment = sub.add_parser("experiment")
    experiment.add_argument("request")
    experiment.add_argument("csv")
    experiment.add_argument("champion")
    experiment.add_argument("database")
    experiment.add_argument("scales")
    experiment.add_argument("--stream", required=True)
    experiment.add_argument("--family", choices=["logistic", "forest"], required=True)
    experiment.add_argument("--threshold", type=float, required=True)
    experiment.add_argument("--observed-at", required=True)
    experiment.add_argument("--budget", type=int, required=True)
    experiment.add_argument("--output", default="artifacts/outputs")
    experiment.add_argument("--reuse", action="store_true")
    experiment.add_argument("--memory-free", action="store_true")
    experiment.add_argument("--trust-artifact", action="store_true")
    benchmark = sub.add_parser("benchmark")
    benchmark.add_argument("--config", required=True)
    args = parser.parse_args()
    if args.command == "benchmark":
        subprocess.run(
            [sys.executable, "scripts/phase6_snapshot.py", "--config", args.config], check=True
        )
        return
    if args.command == "experiment":
        import joblib

        from darwin.adaptation.contracts import Request, append_audit, validate_request
        from darwin.data import read_csv
        from darwin.memory.research import run_memory_research
        from darwin.memory.retrieval import RetrievalPolicy

        request = Request(**json.loads(Path(args.request).read_text(encoding="utf-8-sig")))
        status, reason = validate_request(request)
        if reason:
            append_audit(
                Path(args.output) / "memory-request-audit.jsonl",
                {"request_id": request.request_id, "status": status, "reason": reason},
            )
            raise SystemExit(f"{status}: {reason}")
        if not args.trust_artifact:
            parser.error("joblib executes code; explicitly trust local artifacts before loading")
        policy = RetrievalPolicy(
            scales=json.loads(Path(args.scales).read_text(encoding="utf-8-sig"))
        )
        store = MemoryStore(args.database)
        try:
            root, report, decision = run_memory_research(
                request,
                read_csv(args.csv, "synthetic"),
                joblib.load(args.champion),
                args.family,
                args.threshold,
                args.observed_at,
                args.output,
                store,
                args.stream,
                policy,
                args.budget,
                enable_reuse=args.reuse,
                trust_artifacts=True,
                use_memory=not args.memory_free,
                record_experiences=not args.memory_free,
            )
        finally:
            store.close()
        print(
            json.dumps(
                {
                    "directory": str(root),
                    "status": report["status"],
                    "recommendation": decision.get("recommendation"),
                },
                default=str,
            )
        )
        return
    if args.command in {"retrieve", "rank"}:
        from darwin.adaptation.contracts import Request
        from darwin.memory.fingerprint import Fingerprint
        from darwin.memory.retrieval import RetrievalPolicy, rank, retrieve

        raw = json.loads(Path(args.fingerprint).read_text(encoding="utf-8-sig"))
        raw["schema"] = tuple(raw["schema"])
        current = Fingerprint(**raw)
        policy = RetrievalPolicy(
            scales=json.loads(Path(args.scales).read_text(encoding="utf-8-sig"))
        )
        request = (
            Request(**json.loads(Path(args.request).read_text(encoding="utf-8-sig")))
            if args.command == "rank"
            else None
        )
        cutoff = request.requested_at if request else args.as_of
        if not Path(args.database).is_file():
            parser.error("existing memory database required")
        store = MemoryStore(args.database)
        try:
            found = retrieve(store, args.stream, cutoff, current, policy)
            result = (
                rank(request, found, request.permitted_strategies, args.budget, policy)
                if request
                else found
            )
        finally:
            store.close()
        print(json.dumps(result, indent=2, allow_nan=False, default=str))
        return
    if args.command == "fingerprint":
        value = fingerprint(pd.read_csv(args.csv), args.cutoff, args.family).record()
        with Path(args.output).open("x", encoding="utf-8") as out:
            json.dump(value, out, indent=2, allow_nan=False)
        return
    if not Path(args.database).is_file():
        parser.error("existing memory database required")
    store = MemoryStore(args.database)
    try:
        records = store.as_of(args.stream, args.as_of)
    finally:
        store.close()
    if args.command == "inspect":
        print(json.dumps(records, indent=2, allow_nan=False))
    else:
        with Path(args.output).open("x", encoding="utf-8", newline="") as out:
            writer = csv.DictWriter(
                out, fieldnames=["id", "decision", "fingerprint", "metadata", "outcomes"]
            )
            writer.writeheader()
            for record in records:
                writer.writerow(
                    {
                        key: json.dumps(value, sort_keys=True)
                        if isinstance(value, (dict, list))
                        else value
                        for key, value in record.items()
                    }
                )


if __name__ == "__main__":
    main()
