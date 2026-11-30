"""Local registry simulation CLI; operator names are unauthenticated assertions."""

import argparse
import json
from pathlib import Path

from darwin.registry.store import Registry


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--database", required=True)
    parser.add_argument("--artifact-root", required=True)
    sub = parser.add_subparsers(dest="command", required=True)
    for name in ("list", "audit", "history", "active"):
        sub.add_parser(name)
    for name in ("inspect", "lineage", "verify", "validations"):
        item = sub.add_parser(name)
        item.add_argument("model")
    item = sub.add_parser("register")
    item.add_argument("model")
    item.add_argument("artifact")
    item.add_argument("metadata_json")
    item.add_argument("--parent")
    item = sub.add_parser("validate")
    item.add_argument("model")
    item.add_argument("evidence_json")
    item = sub.add_parser("request")
    item.add_argument("action", choices=("promote", "rollback"))
    item.add_argument("model")
    item.add_argument("operator")
    item.add_argument("reason")
    item.add_argument("policy_json")
    item = sub.add_parser("decide")
    item.add_argument("request")
    item.add_argument("operator")
    item.add_argument("decision", choices=("approve", "reject"))
    item = sub.add_parser("execute")
    item.add_argument("request")
    item.add_argument("operator")
    item = sub.add_parser("export")
    item.add_argument("output")
    args = parser.parse_args()
    r = Registry(args.database, args.artifact_root)
    try:

        def rows(query, values=()):
            return [dict(x) for x in r.db.execute(query, values)]

        def read(path):
            return json.loads(Path(path).read_text(encoding="utf-8"))

        command = args.command
        if command == "list":
            out = rows("SELECT id,parent,created FROM models ORDER BY created,id")
        elif command == "active":
            out = {"active": r.active()}
        elif command in ("audit", "history"):
            out = rows("SELECT * FROM audit ORDER BY seq")
            if command == "history":
                out = [x for x in out if x["event"] in ("promote", "rollback")]
        elif command == "inspect":
            out = r.model(args.model)
        elif command == "lineage":
            out = r.lineage(args.model)
        elif command == "verify":
            out = {"valid": r.verify(args.model)}
        elif command == "validations":
            out = rows("SELECT * FROM validations WHERE model=?", (args.model,))
        elif command == "register":
            out = {
                "model": r.register(
                    args.model, args.artifact, read(args.metadata_json), args.parent
                )
            }
        elif command == "validate":
            out = {"validation": r.validate(args.model, read(args.evidence_json))}
        elif command == "request":
            out = {
                "request": r.request(
                    args.action, args.model, args.operator, args.reason, read(args.policy_json)
                )
            }
        elif command == "decide":
            r.decide(args.request, args.operator, args.decision == "approve")
            out = {"decision": args.decision}
        elif command == "execute":
            r.execute(args.request, args.operator)
            out = {"active": r.active()}
        else:
            out = {
                "models": rows("SELECT * FROM models"),
                "states": rows("SELECT * FROM states"),
                "validations": rows("SELECT * FROM validations"),
                "requests": rows("SELECT * FROM requests"),
                "audit": rows("SELECT * FROM audit"),
                "active": r.active(),
            }
            with Path(args.output).open("x", encoding="utf-8") as f:
                json.dump(out, f, indent=2)
            out = {"exported": args.output}
        print(json.dumps(out, indent=2))
    finally:
        r.close()


if __name__ == "__main__":
    main()
