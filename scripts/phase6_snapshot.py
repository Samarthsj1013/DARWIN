"""Run a Phase 6 study from a new isolated source snapshot."""

import argparse
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("--config")
p.add_argument("--negative-seed", type=int)
a = p.parse_args()
if (a.config is None) == (a.negative_seed is None):
    p.error("provide exactly one of --config or --negative-seed")
root = Path(__file__).resolve().parents[1]
outputs = root / "artifacts" / "outputs"
outputs.mkdir(parents=True, exist_ok=True)
snapshot = outputs / ("phase6-workspace-" + uuid.uuid4().hex)
snapshot.mkdir()
for name in ("src", "scripts", "configs"):
    shutil.copytree(
        root / name, snapshot / name, ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
    )
shutil.copy2(root / "requirements-lock.txt", snapshot / "requirements-lock.txt")
env = os.environ.copy()
env["PYTHONPATH"] = str(snapshot / "src")
print("SNAPSHOT", snapshot, flush=True)
command = (
    [sys.executable, "scripts/phase6_study.py", "--config", a.config, "--output", str(outputs)]
    if a.config
    else [
        sys.executable,
        "scripts/phase6_negative.py",
        "--seed",
        str(a.negative_seed),
        "--output",
        str(outputs),
    ]
)
subprocess.run(
    command,
    cwd=snapshot,
    env=env,
    check=True,
)
