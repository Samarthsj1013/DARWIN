"""Synthetic transactions, local ULB adapter, validation and temporal splits."""

from dataclasses import dataclass

import numpy as np
import pandas as pd

NUMERIC = [
    "amount",
    "account_age_days",
    "frequency",
    "historical_spend",
    "device_familiarity",
    "hour",
]
CATEGORICAL = ["merchant", "channel", "region"]
ULB_FEATURES = [f"V{i}" for i in range(1, 29)] + ["Amount"]


def generate(
    size=20000, prevalence=0.05, seed=42, delay_hours=12, signal="moderate", interval_minutes=1.0
):
    if (
        isinstance(size, bool)
        or not isinstance(size, int)
        or size < 10
        or not np.isfinite(prevalence)
        or not 0 < prevalence < 1
        or not np.isfinite(delay_hours)
        or delay_hours < 0
        or not np.isfinite(interval_minutes)
        or interval_minutes <= 0
        or signal not in {"legacy", "weak", "moderate", "strong"}
    ):
        raise ValueError("invalid size, prevalence, delay, interval or signal")
    rng = np.random.default_rng(seed)
    amount = rng.lognormal(3.5, 0.9, size)
    age = rng.exponential(500, size)
    frequency = rng.poisson(5, size)
    spend = rng.lognormal(3.5, 0.7, size)
    familiar = rng.beta(3, 2, size)
    hour = rng.integers(0, 24, size)
    merchant = rng.choice(["retail", "travel", "food"], size)
    channel = rng.choice(["online", "card"], size)
    region = rng.choice(["north", "south", "west"], size)
    score = (
        0.55 * np.log1p(amount / (spend + 1))
        + 0.6 * (1 - familiar)
        + 0.4 * (channel == "online")
        + 0.25 * (hour < 5)
        - 0.0002 * age
    )
    if signal != "legacy":
        strength = {"weak": 0.5, "moderate": 1.0, "strong": 1.5}[signal]
        score = strength * (
            1.25 * np.log1p(amount / (spend + 1))
            + 1.4 * (1 - familiar)
            + 0.10 * frequency
            - 0.0005 * age
            + 0.65 * (channel == "online")
            + 0.6 * ((channel == "online") & (merchant == "travel"))
            + 0.35 * (hour < 5)
        )
    # Calibrate expected prevalence without enforcing exact class counts.
    low, high = -30.0, 10.0
    for _ in range(80):
        mid = (low + high) / 2
        if np.mean(1 / (1 + np.exp(-(score + mid)))) < prevalence:
            low = mid
        else:
            high = mid
    fraud = rng.binomial(1, 1 / (1 + np.exp(-(score + mid))))
    timestamp = pd.Timestamp("2020-01-01", tz="UTC") + pd.to_timedelta(
        np.arange(size) * interval_minutes, unit="min"
    )
    return pd.DataFrame(
        {
            "transaction_id": [f"tx-{i:08d}" for i in range(size)],
            "timestamp": timestamp,
            "amount": amount,
            "account_age_days": age,
            "frequency": frequency,
            "historical_spend": spend,
            "device_familiarity": familiar,
            "hour": hour,
            "merchant": merchant,
            "channel": channel,
            "region": region,
            "fraud": fraud,
            "label_available_at": timestamp + pd.to_timedelta(delay_hours, unit="h"),
        }
    )


def read_csv(path, kind, delay_hours=0):
    df = pd.read_csv(path)
    if kind == "ulb":
        required = {"Time", "Class", *ULB_FEATURES}
        missing = required - set(df.columns)
        if missing:
            raise ValueError(f"ULB missing columns: {sorted(missing)}")
        seconds = pd.to_numeric(df["Time"], errors="coerce")
        if seconds.isna().any() or (seconds < 0).any():
            raise ValueError("ULB Time must contain nonnegative numbers")
        df["transaction_id"] = [f"ulb-{i:09d}" for i in range(len(df))]
        df["timestamp"] = pd.Timestamp("2000-01-01", tz="UTC") + pd.to_timedelta(seconds, unit="s")
        df["label_available_at"] = df["timestamp"] + pd.to_timedelta(delay_hours, unit="h")
        df["fraud"] = df["Class"]
    for col in ("timestamp", "label_available_at"):
        if col in df:
            df[col] = pd.to_datetime(df[col], errors="coerce", utc=True)
    return df


def validate(df, kind="synthetic", min_per_class=1):
    if kind not in ("synthetic", "ulb"):
        raise ValueError("unknown dataset kind")
    features = NUMERIC + CATEGORICAL if kind == "synthetic" else ULB_FEATURES
    required = ["transaction_id", "timestamp", "label_available_at", "fraud", *features]
    missing = sorted(set(required) - set(df.columns))
    if missing:
        raise ValueError(f"missing columns: {missing}")
    if df.empty:
        raise ValueError("dataset is empty")
    errors = []
    if df[required].isna().any().any():
        errors.append("required values contain missing entries")
    if df.transaction_id.duplicated().any():
        errors.append("duplicate transaction_id")
    if not pd.api.types.is_datetime64_any_dtype(
        df.timestamp
    ) or not pd.api.types.is_datetime64_any_dtype(df.label_available_at):
        errors.append("timestamps must be valid datetime values")
    elif (df.label_available_at < df.timestamp).any():
        errors.append("label available before transaction")
    if not df.fraud.isin([0, 1]).all():
        errors.append("fraud labels must be 0 or 1")
    if any((df.fraud == cls).sum() < min_per_class for cls in (0, 1)):
        errors.append(f"at least {min_per_class} examples of each class required")
    nums = NUMERIC if kind == "synthetic" else ULB_FEATURES
    for col in nums:
        if not pd.api.types.is_numeric_dtype(df[col]) or not np.isfinite(df[col]).all():
            errors.append(f"{col} must be finite numeric")
    amount = "amount" if kind == "synthetic" else "Amount"
    if pd.api.types.is_numeric_dtype(df[amount]) and (df[amount] < 0).any():
        errors.append("amount must be nonnegative")
    if kind == "synthetic":
        for col, allowed in {
            "merchant": {"retail", "travel", "food"},
            "channel": {"online", "card"},
            "region": {"north", "south", "west"},
        }.items():
            if not df[col].isin(allowed).all():
                errors.append(f"invalid {col}")
        for col in ("account_age_days", "frequency", "historical_spend"):
            if pd.api.types.is_numeric_dtype(df[col]) and (df[col] < 0).any():
                errors.append(f"invalid {col}")
        if pd.api.types.is_numeric_dtype(df.hour) and not df.hour.between(0, 23).all():
            errors.append("invalid hour")
        if (
            pd.api.types.is_numeric_dtype(df.device_familiarity)
            and not df.device_familiarity.between(0, 1).all()
        ):
            errors.append("invalid device_familiarity")
    if errors:
        raise ValueError("; ".join(errors))
    return {"rows": len(df), "fraud": int((df.fraud == 1).sum())}


@dataclass
class Splits:
    train: pd.DataFrame
    validation: pd.DataFrame
    test: pd.DataFrame
    cutoffs: dict
    counts: dict


def chronological_split(df, train_fraction=0.6, validation_fraction=0.2):
    if not (
        0 < train_fraction < 1
        and 0 < validation_fraction < 1
        and train_fraction + validation_fraction < 1
    ):
        raise ValueError("invalid split fractions")
    ordered = df.sort_values(["timestamp", "transaction_id"], kind="stable").reset_index(drop=True)
    # Assign the whole timestamp group to its earlier partition.
    first = ordered.timestamp.iloc[int(len(ordered) * train_fraction) - 1]
    second = ordered.timestamp.iloc[int(len(ordered) * (train_fraction + validation_fraction)) - 1]
    if first >= second:
        raise ValueError("not enough distinct timestamps for disjoint splits")
    raw = {
        "train": ordered[ordered.timestamp <= first],
        "validation": ordered[(ordered.timestamp > first) & (ordered.timestamp <= second)],
        "test": ordered[ordered.timestamp > second],
    }
    train = raw["train"][raw["train"].label_available_at <= first]
    val = raw["validation"][raw["validation"].label_available_at <= second]
    test = raw["test"]  # retrospective evaluation only
    if train.empty or train.fraud.nunique() != 2:
        raise ValueError("train: insufficient eligible examples of both classes")
    if test.empty:
        raise ValueError("test: no observations")
    counts = {
        name: {"total": len(part), "eligible": len(eligible), "excluded": len(part) - len(eligible)}
        for (name, part), eligible in zip(raw.items(), (train, val, test), strict=True)
    }
    return Splits(
        train,
        val,
        test,
        {
            "train": first.isoformat(),
            "validation": second.isoformat(),
            "test_end": ordered.timestamp.max().isoformat(),
        },
        counts,
    )
