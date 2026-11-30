"""Run a study from a uniquely copied, fingerprinted workspace."""

import argparse
import os
import shutil
import subprocess
import sys
import uuid
from pathlib import Path


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--stage", choices=["development", "final"], required=True)
    parser.add_argument("--repeat-seed", type=int)
    args = parser.parse_args()
    root = Path(__file__).resolve().parents[1]
    outputs = root / "artifacts" / "outputs"
    outputs.mkdir(parents=True, exist_ok=True)
    snapshot = outputs / ("phase45-workspace-" + uuid.uuid4().hex)
    snapshot.mkdir()
    for name in ("src", "scripts", "configs"):
        shutil.copytree(
            root / name, snapshot / name, ignore=shutil.ignore_patterns("__pycache__", "*.pyc")
        )
    shutil.copy2(root / "requirements-lock.txt", snapshot / "requirements-lock.txt")
    env = os.environ.copy()
    env["PYTHONPATH"] = str(snapshot / "src")
    command = [
        sys.executable,
        "scripts/phase45_study.py",
        f"configs/phase45/{args.stage}.json",
        "--output",
        str(outputs),
    ]
    if args.repeat_seed is not None:
        command += ["--repeat-seed", str(args.repeat_seed)]
    print("SNAPSHOT", snapshot, flush=True)
    subprocess.run(command, cwd=snapshot, env=env, check=True)


if __name__ == "__main__":
    main()
