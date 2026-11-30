"""Run a fixed Phase 3 scenario suite; reports are local research artifacts."""

import json
from dataclasses import replace
from pathlib import Path
from uuid import uuid4

from darwin.phase3 import execute
from darwin.scenarios import Scenario


def main():
    root = Path("artifacts/outputs") / ("phase3-suite-" + uuid4().hex)
    root.mkdir(parents=True, exist_ok=False)
    results = []
    for file in sorted(Path("configs/scenarios").glob("*.json")):
        config = Scenario(**json.loads(file.read_text(encoding="utf-8")))
        seeds = (201, 202) if config.name in {"stationary", "sudden_concept"} else (201,)
        for seed in seeds:
            path, summary = execute(replace(config, seed=seed), root)
            results.append({"path": str(path), "summary": summary})
            print(f"{config.name} seed={seed} complete: {path}", flush=True)
    (root / "index.json").write_text(
        json.dumps(results, indent=2, allow_nan=False), encoding="utf-8"
    )
    print(f"SUITE {root}", flush=True)


if __name__ == "__main__":
    main()
