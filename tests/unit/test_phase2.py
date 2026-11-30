import numpy as np
import pandas as pd
import pytest
from pandas.testing import assert_frame_equal

from darwin.baseline import experiment, metrics, preprocessing
from darwin.data import CATEGORICAL, NUMERIC, chronological_split, generate, read_csv, validate


def test_generator_determinism_and_prevalence():
    first = generate(3000, 0.12, 7, 2)
    assert_frame_equal(first, generate(3000, 0.12, 7, 2))
    assert abs(first.fraud.mean() - 0.12) < 0.03
    assert first.transaction_id.is_unique and first.timestamp.is_monotonic_increasing
    validate(first)
    with pytest.raises(ValueError):
        generate(100, 1.0)


def test_validation_rejects_bad_rows():
    base = generate(200, 0.2)
    for field, value in (
        ("amount", -1),
        ("fraud", 2),
        ("channel", "bad"),
        ("timestamp", pd.NaT),
        ("label_available_at", pd.NaT),
    ):
        bad = base.copy()
        bad.loc[0, field] = value
        with pytest.raises(ValueError):
            validate(bad)
    bad = base.copy()
    bad.loc[1, "transaction_id"] = bad.loc[0, "transaction_id"]
    with pytest.raises(ValueError, match="duplicate"):
        validate(bad)
    with pytest.raises(ValueError, match="missing columns"):
        validate(base.drop(columns="amount"))
    with pytest.raises(ValueError, match="empty"):
        validate(base.iloc[:0])
    bad = base.copy()
    bad["fraud"] = 0
    with pytest.raises(ValueError, match="each class"):
        validate(bad)
    bad = base.copy()
    bad.loc[0, "label_available_at"] = bad.loc[0, "timestamp"] - pd.Timedelta(hours=1)
    with pytest.raises(ValueError, match="before"):
        validate(bad)


def test_split_time_ties_and_label_visibility():
    df = generate(500, 0.2, 12, 0.5)
    df.loc[300, "timestamp"] = df.loc[299, "timestamp"]
    split = chronological_split(df)
    assert split.train.timestamp.max() < split.validation.timestamp.min()
    assert split.validation.timestamp.max() < split.test.timestamp.min()
    assert set(split.train.transaction_id).isdisjoint(split.validation.transaction_id)
    assert (split.train.label_available_at <= pd.Timestamp(split.cutoffs["train"])).all()
    assert (split.validation.label_available_at <= pd.Timestamp(split.cutoffs["validation"])).all()
    assert split.counts["train"]["excluded"] > 0 and split.counts["validation"]["excluded"] > 0
    hidden = df.copy()
    hidden.loc[hidden.timestamp <= pd.Timestamp(split.cutoffs["train"]), "label_available_at"] = (
        pd.Timestamp("2030-01-01", tz="UTC")
    )
    with pytest.raises(ValueError, match="train"):
        chronological_split(hidden)
    hidden = df.copy()
    mask = (hidden.timestamp > pd.Timestamp(split.cutoffs["train"])) & (
        hidden.timestamp <= pd.Timestamp(split.cutoffs["validation"])
    )
    hidden.loc[mask, "label_available_at"] = pd.Timestamp("2030-01-01", tz="UTC")
    assert chronological_split(hidden).validation.empty


def test_preprocessing_train_only_unknown_category():
    df = generate(300, 0.2, 3, 0)
    splits = chronological_split(df)
    features = NUMERIC + CATEGORICAL
    pipe = preprocessing("synthetic").fit(splits.train[features])
    mean = pipe.named_transformers_["numeric"].named_steps["scale"].mean_[0]
    changed = splits.validation[features].copy()
    changed["amount"] = 999999.0
    changed["channel"] = "unseen"
    assert pipe.transform(changed).shape[0] == len(changed)
    assert pipe.named_transformers_["numeric"].named_steps["scale"].mean_[0] == mean
    assert np.isclose(mean, splits.train.amount.mean())


def test_metrics_and_undefined():
    result = metrics(np.array([0, 0, 1, 1]), np.array([0.1, 0.8, 0.7, 0.2]), 0.5)
    assert result["confusion_matrix"] == [[1, 1], [1, 1]]
    assert result["precision"] == 0.5 and result["recall"] == 0.5
    assert metrics(np.array([0, 0]), np.array([0.1, 0.2]), 0.5)["roc_auc"] is None
    assert metrics(np.array([0, 0]), np.array([0.1, 0.2]), 0.5)["precision"] is None


def test_end_to_end_and_artifacts(tmp_path):
    df = generate(600, 0.15, 42, 1)
    first, report = experiment(
        df, "synthetic", tmp_path, seed=42, model_params={"forest": {"n_estimators": 5}}
    )
    second, second_report = experiment(
        df, "synthetic", tmp_path, seed=42, model_params={"forest": {"n_estimators": 5}}
    )
    assert first != second and (first / "report.json").exists() and (first / "metrics.csv").exists()
    assert (first / "logistic.joblib").exists()
    import joblib

    fitted = joblib.load(first / "logistic.joblib")
    assert fitted.predict_proba(df[NUMERIC + CATEGORICAL].head(2)).shape == (2, 2)
    assert (
        report["models"]["forest"]["splits"]["test"]["confusion_matrix"]
        == second_report["models"]["forest"]["splits"]["test"]["confusion_matrix"]
    )
    assert set(report["models"]) == {"dummy", "logistic", "forest"}
    assert report["models"]["forest"]["splits"]["test"]["n"] > 0
    csv = tmp_path / "source.csv"
    df.to_csv(csv, index=False)
    assert len(read_csv(csv, "synthetic")) == len(df)
    with pytest.raises(ValueError, match="ULB missing"):
        read_csv(csv, "ulb")


def test_unavailable_label_mutations_do_not_reach_training_or_threshold():
    df = generate(1000, 0.2, 42, 1)
    original = chronological_split(df)
    modified = df.copy()
    train_cutoff = pd.Timestamp(original.cutoffs["train"])
    validation_cutoff = pd.Timestamp(original.cutoffs["validation"])
    unavailable = (
        (modified.timestamp <= train_cutoff) & (modified.label_available_at > train_cutoff)
    ) | (
        (modified.timestamp > train_cutoff)
        & (modified.timestamp <= validation_cutoff)
        & (modified.label_available_at > validation_cutoff)
    )
    modified.loc[unavailable, "fraud"] = 1 - modified.loc[unavailable, "fraud"]
    changed = chronological_split(modified)
    assert_frame_equal(original.train, changed.train)
    assert_frame_equal(original.validation, changed.validation)


def test_cli_refuses_untrusted_artifact(tmp_path, monkeypatch):
    import sys

    from darwin.cli import main

    path = tmp_path / "data.csv"
    generate(200, 0.2, 1, 0).to_csv(path, index=False)
    monkeypatch.setattr(sys, "argv", ["darwin", "evaluate", str(path), "untrusted.joblib"])
    with pytest.raises(SystemExit) as exc:
        main()
    assert exc.value.code == 2
