"""Versioned, controlled synthetic scenarios; truth never enters model features."""

from dataclasses import asdict, dataclass

import numpy as np
import pandas as pd

from darwin.data import generate


@dataclass(frozen=True)
class Scenario:
    version: int = 1
    name: str = "stationary"
    pattern: str = "stationary"
    mechanism: str = "none"
    seed: int = 201
    train_size: int = 6000
    validation_size: int = 2000
    evaluation_size: int = 2000
    onset: int = 1000
    duration: int = 500
    intensity: float = 1.0
    affected_feature: str = "amount"
    recurrence: int = 600
    label_delay_hours: float = 1.0
    delay_mode: str = "fixed"
    missing_fraction: float = 0.0
    monitoring_every: int = 250
    window_count: int = 500
    window_hours: float = 8.0

    def __post_init__(self):
        if not self.name or any(
            not np.isfinite(value)
            for value in (
                self.intensity,
                self.label_delay_hours,
                self.missing_fraction,
                self.window_hours,
            )
        ):
            raise ValueError("scenario numeric values must be finite")
        if self.version != 1 or self.pattern not in {
            "stationary",
            "sudden",
            "gradual",
            "incremental",
            "recurring",
        }:
            raise ValueError("invalid version or pattern")
        if self.mechanism not in {"none", "covariate", "concept", "prior", "combined"}:
            raise ValueError("invalid mechanism")
        if self.affected_feature not in {"amount", "frequency", "device_familiarity"}:
            raise ValueError("unsupported affected feature")
        if (
            (self.pattern == "stationary") != (self.mechanism == "none")
            or min(
                self.train_size,
                self.validation_size,
                self.evaluation_size,
                self.duration,
                self.recurrence,
                self.monitoring_every,
                self.window_count,
            )
            < 1
            or not 0 <= self.onset < self.evaluation_size
            or self.intensity < 0
            or self.label_delay_hours < 0
            or not 0 <= self.missing_fraction < 1
            or self.window_hours <= 0
            or self.delay_mode not in {"fixed", "exponential"}
        ):
            raise ValueError("invalid scenario settings")


def progress(config):
    i = np.arange(config.evaluation_size)
    elapsed = i - config.onset
    if config.pattern == "stationary":
        return np.zeros(len(i))
    if config.pattern == "sudden":
        return (elapsed >= 0).astype(float)
    if config.pattern == "gradual":
        return np.clip((elapsed + 1) / config.duration, 0, 1)
    if config.pattern == "incremental":
        return np.minimum(np.maximum(elapsed // config.duration + 1, 0), 4) / 4
    return ((elapsed >= 0) & ((np.maximum(elapsed, 0) // config.recurrence) % 2 == 0)).astype(float)


def score(df):
    return (
        1.25 * np.log1p(df.amount / (df.historical_spend + 1))
        + 1.4 * (1 - df.device_familiarity)
        + 0.10 * df.frequency
        - 0.0005 * df.account_age_days
        + 0.65 * (df.channel == "online")
        + 0.6 * ((df.channel == "online") & (df.merchant == "travel"))
        + 0.35 * (df.hour < 5)
    )


def make_scenario(config):
    """Return data and separate oracle timeline. Training/validation never drift."""
    total = config.train_size + config.validation_size + config.evaluation_size
    data = generate(total, 0.05, config.seed, config.label_delay_hours)
    begin = config.train_size + config.validation_size
    strength = progress(config) * config.intensity
    raw = data.iloc[begin:].copy()
    if config.mechanism in {"covariate", "combined"}:
        if config.affected_feature == "amount":
            raw["amount"] *= np.exp(0.7 * strength)
        elif config.affected_feature == "frequency":
            raw["frequency"] *= 1 + strength
        else:
            raw["device_familiarity"] = np.clip(raw.device_familiarity * (1 - 0.5 * strength), 0, 1)
        data[config.affected_feature] = data[config.affected_feature].astype(float)
        data.loc[data.index[begin:], config.affected_feature] = raw[
            config.affected_feature
        ].to_numpy()
    # Estimate the intercept from training features, shared across scenarios.
    initial_score = score(data.iloc[: config.train_size]).to_numpy()
    low, high = -30.0, 10.0
    for _ in range(80):
        middle = (low + high) / 2
        if np.mean(1 / (1 + np.exp(-(initial_score + middle)))) < 0.05:
            low = middle
        else:
            high = middle
    risk = score(raw).to_numpy() + middle
    if config.mechanism in {"concept", "combined"}:
        risk += strength * (
            -2.0 * np.log1p(raw.amount / (raw.historical_spend + 1)).to_numpy() + 1.0
        )
    # An intercept shift changes P(Y|X); it is not pure prior shift.
    if config.mechanism in {"prior", "combined"}:
        risk += strength * 0.8
    rng = np.random.default_rng(config.seed + 23000)
    data.loc[data.index[begin:], "fraud"] = (
        rng.random(config.evaluation_size) < 1 / (1 + np.exp(-risk))
    ).astype(int)
    label_rng = np.random.default_rng(config.seed + 30000)
    delays = (
        np.full(config.evaluation_size, config.label_delay_hours)
        if config.delay_mode == "fixed"
        else label_rng.exponential(config.label_delay_hours, config.evaluation_size)
    )
    absent = label_rng.random(config.evaluation_size) < config.missing_fraction
    available = (data.timestamp.iloc[begin:] + pd.to_timedelta(delays, unit="h")).dt.round("us")
    data.loc[data.index[begin:], "label_available_at"] = available.to_numpy()
    data.loc[data.index[begin:][absent], "label_available_at"] = pd.NaT
    truth = {
        "config": asdict(config),
        "evaluation_start": data.timestamp.iloc[begin].isoformat(),
        "onset_time": data.timestamp.iloc[begin + config.onset].isoformat(),
        "strength": strength.tolist(),
        "note": "oracle only; prior changes conditional probability",
    }
    return data, truth
