"""Read-only environment diagnostics."""

import json
import platform
import sys
from importlib import metadata

PACKAGES = (
    "numpy",
    "pandas",
    "scipy",
    "scikit-learn",
    "river",
    "pydantic",
    "pytest",
    "pytest-cov",
    "ruff",
)


def environment_info():
    packages = {}
    for name in PACKAGES:
        try:
            packages[name] = metadata.version(name)
        except metadata.PackageNotFoundError:
            packages[name] = None
    return {
        "python": platform.python_version(),
        "executable": sys.executable,
        "platform": platform.platform(),
        "packages": packages,
    }


if __name__ == "__main__":
    print(json.dumps(environment_info(), indent=2))
