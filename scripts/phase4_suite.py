"""Prespecified independent-seed Phase 4 scenario comparison."""

import json
from pathlib import Path
from uuid import uuid4

from darwin.phase4 import execute
from darwin.scenarios import Scenario


def main():
    root = Path("artifacts/outputs") / ("phase4-suite-" + uuid4().hex)
    root.mkdir(parents=True, exist_ok=False)
    designs = [
        ("stationary", "stationary", "none", 1.0, 1.0, 0.0, False),
        ("covariate", "sudden", "covariate", 1.0, 1.0, 0.0, False),
        ("concept", "sudden", "concept", 1.0, 1.0, 0.0, False),
        ("gradual", "gradual", "concept", 1.0, 1.0, 0.0, False),
        ("incremental", "incremental", "covariate", 1.0, 1.0, 0.0, False),
        ("recurring", "recurring", "concept", 1.0, 1.0, 0.0, False),
        ("prior", "sudden", "prior", 1.0, 1.0, 0.0, False),
        ("combined", "gradual", "combined", 1.0, 1.0, 0.0, False),
        ("delayed", "sudden", "concept", 1.0, 12.0, 0.0, False),
        ("missing", "sudden", "concept", 1.0, 3.0, 0.35, False),
        ("weak", "sudden", "covariate", 0.35, 1.0, 0.0, False),
        ("quality", "sudden", "covariate", 1.0, 1.0, 0.0, True),
    ]
    results = []
    for name, pattern, mechanism, intensity, delay, missing, quality in designs:
        seeds = (
            (401, 402, 403, 404, 405) if name in {"stationary", "covariate", "concept"} else (401,)
        )
        for seed in seeds:
            config = Scenario(
                name=name,
                pattern=pattern,
                mechanism=mechanism,
                seed=seed,
                train_size=6000,
                validation_size=2000,
                evaluation_size=5000,
                onset=2500,
                duration=750,
                recurrence=600,
                monitoring_every=250,
                window_count=500,
                window_hours=8,
                intensity=intensity,
                label_delay_hours=delay,
                missing_fraction=missing,
                delay_mode="exponential" if missing else "fixed",
                affected_feature="frequency" if name == "incremental" else "amount",
            )
            path, result = execute(config, root, quality=quality)
            results.append({"scenario": name, "seed": seed, "path": str(path), "result": result})
            (root / "partial.json").write_text(
                json.dumps(results, indent=2, allow_nan=False), encoding="utf-8"
            )
            print(f"{name} seed {seed}: {path}", flush=True)
    (root / "index.json").write_text(
        json.dumps(results, indent=2, allow_nan=False), encoding="utf-8"
    )
    print(f"SUITE {root}", flush=True)


if __name__ == "__main__":
    main()
