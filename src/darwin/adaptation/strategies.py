"""Declarative, auditable strategy boundaries for offline candidate research."""

from dataclasses import asdict, dataclass


@dataclass(frozen=True)
class StrategySpec:
    identifier: str
    category: str
    supported_champions: tuple[str, ...]
    data_requirements: tuple[str, ...]
    generation_method: str
    estimated_training_fits: int
    failure_outcome: str = "incompatible model or data or insufficient evidence"

    def metadata(self):
        return asdict(self)


CATALOG = {
    "historical_reuse": StrategySpec(
        "historical_reuse",
        "historical artifact evaluation",
        ("logistic", "forest"),
        ("compatible prior artifact", "comparison"),
        "verify and evaluate prior model",
        0,
    ),
    "none": StrategySpec(
        "none",
        "champion retention",
        ("logistic", "forest"),
        ("comparison",),
        "reuse frozen champion",
        0,
    ),
    "full_logistic": StrategySpec(
        "full_logistic",
        "same-family retraining",
        ("logistic",),
        ("historical", "adaptation"),
        "fit logistic pipeline",
        1,
    ),
    "full_forest": StrategySpec(
        "full_forest",
        "same-family retraining",
        ("forest",),
        ("historical", "adaptation"),
        "fit forest pipeline",
        1,
    ),
    "recent_logistic": StrategySpec(
        "recent_logistic",
        "recent-window retraining",
        ("logistic",),
        ("recent",),
        "fit logistic pipeline",
        1,
    ),
    "recent_forest": StrategySpec(
        "recent_forest",
        "recent-window retraining",
        ("forest",),
        ("recent",),
        "fit forest pipeline",
        1,
    ),
    "incremental_sgd": StrategySpec(
        "incremental_sgd",
        "incremental model family",
        ("logistic", "forest"),
        ("historical", "adaptation"),
        "initialize and partial_fit SGD",
        1,
    ),
    "alternative_logistic": StrategySpec(
        "alternative_logistic",
        "alternative family",
        ("logistic", "forest"),
        ("historical", "adaptation"),
        "fit logistic pipeline",
        1,
    ),
    "alternative_forest": StrategySpec(
        "alternative_forest",
        "alternative family",
        ("logistic", "forest"),
        ("historical", "adaptation"),
        "fit forest pipeline",
        1,
    ),
    "threshold": StrategySpec(
        "threshold",
        "decision threshold",
        ("logistic", "forest"),
        ("threshold",),
        "reuse champion and select threshold",
        0,
    ),
    "sigmoid": StrategySpec(
        "sigmoid",
        "probability recalibration",
        ("logistic", "forest"),
        ("calibration", "threshold"),
        "fit sigmoid to frozen champion scores",
        1,
    ),
}
