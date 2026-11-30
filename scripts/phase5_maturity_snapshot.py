"""Execute Phase 5 study in a fresh copied workspace."""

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
snapshot = outputs / ("phase5-maturity-workspace-" + uuid.uuid4().hex)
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
        "scripts/phase5_maturity_study.py",
        "--stage",
        a.stage,
        "--output",
        str(outputs),
    ],
    cwd=snapshot,
    env=env,
    check=True,
)
