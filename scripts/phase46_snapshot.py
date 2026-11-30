"""Isolate phase 4.6 benchmark source, then execute from the copy."""

import argparse
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path

p = argparse.ArgumentParser()
p.add_argument("--stage", choices=["development", "final", "repeat"], required=True)
a = p.parse_args()
root = Path(__file__).resolve().parents[1]
outputs = root / "artifacts" / "outputs"
outputs.mkdir(parents=True, exist_ok=True)
snapshot = outputs / ("phase46-workspace-" + uuid.uuid4().hex)
snapshot.mkdir()
for name in ("src", "scripts", "configs"):
    shutil.copytree(
        root / name, snapshot / name, ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
    )
shutil.copy2(root / "requirements-lock.txt", snapshot / "requirements-lock.txt")
env = os.environ.copy()
env["PYTHONPATH"] = str(snapshot / "src")
print("SNAPSHOT", snapshot, flush=True)
subprocess.run(
    [
        sys.executable,
        "scripts/phase46_study.py",
        "--stage",
        a.stage,
        "--output",
        str(outputs),
        "--historical",
        str(outputs / "phase45-final-706867b7bdc3440b92214ffad46cdf18" / "results.json"),
    ],
    cwd=snapshot,
    env=env,
    check=True,
)
