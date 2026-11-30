"""Validated experiment settings."""

import json
from pathlib import Path

from pydantic import BaseModel, ConfigDict, Field, model_validator


class ExperimentConfig(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    name: str = Field(pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]*$")
    seed: int = Field(ge=0, le=2**32 - 1)
    train_fraction: float = Field(gt=0, lt=1)
    validation_fraction: float = Field(gt=0, lt=1)

    @model_validator(mode="after")
    def validate_split(self):
        if self.train_fraction + self.validation_fraction >= 1:
            raise ValueError("split must leave a test fraction")
        return self


def load_config(path: Path) -> ExperimentConfig:
    with path.open(encoding="utf-8") as stream:
        return ExperimentConfig.model_validate(json.load(stream))
