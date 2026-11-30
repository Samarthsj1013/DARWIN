import json
import logging

import pytest
from pydantic import ValidationError

from darwin.core.config import ExperimentConfig, load_config
from darwin.core.diagnostics import environment_info
from darwin.core.logging import JsonFormatter
from darwin.core.paths import ProjectPaths
from darwin.core.randomness import seeded_generators


def test_config(tmp_path):
    path = tmp_path / "config.json"
    values = {"name": "run", "seed": 42, "train_fraction": 0.6, "validation_fraction": 0.2}
    path.write_text(json.dumps(values))
    assert load_config(path).seed == 42
    with pytest.raises(FileNotFoundError):
        load_config(tmp_path / "missing")
    path.write_text("{")
    with pytest.raises(json.JSONDecodeError):
        load_config(path)
    for change in (
        {"seed": -1},
        {"name": "../bad"},
        {"train_fraction": 0.9},
        {"extra": 1},
        {"seed": True},
    ):
        with pytest.raises(ValidationError):
            ExperimentConfig.model_validate(values | change)


def test_paths(tmp_path):
    paths = ProjectPaths(tmp_path)
    assert paths.output_directory("artifacts/outputs/run").is_dir()
    with pytest.raises(FileNotFoundError):
        paths.existing("missing")
    for path in ("../escape", str(tmp_path.parent), "data/raw"):
        with pytest.raises(ValueError):
            paths.output_directory(path)
    file = tmp_path / "file"
    file.write_text("x")
    with pytest.raises(NotADirectoryError):
        ProjectPaths(file)


def test_randomness():
    p1, n1 = seeded_generators(42)
    p2, n2 = seeded_generators(42)
    assert [p1.random() for _ in range(4)] == [p2.random() for _ in range(4)]
    assert (n1.random(4) == n2.random(4)).all()
    for invalid in (-1, 2**32, True):
        with pytest.raises(ValueError):
            seeded_generators(invalid)


def test_logging_and_diagnostics():
    record = logging.LogRecord("darwin", logging.INFO, "", 1, "hello %s", ("world",), None)
    assert json.loads(JsonFormatter().format(record))["message"] == "hello world"
    assert environment_info()["packages"]["numpy"]
