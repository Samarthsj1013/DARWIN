"""Single-process virtual-time replay and label-aware monitoring."""

import heapq
import time

import numpy as np
import pandas as pd

from darwin.baseline import metrics
from darwin.data import CATEGORICAL, NUMERIC

FEATURES = NUMERIC + CATEGORICAL


class VirtualClock:
    def __init__(self):
        self.now = None

    def advance(self, timestamp):
        timestamp = pd.Timestamp(timestamp)
        if self.now is not None and timestamp < self.now:
            raise ValueError("clock cannot go backwards")
        self.now = timestamp


def calibration(records, bins=10):
    if not records:
        return {"n": 0, "brier": None, "ece": None, "bins": []}
    y = np.array([r["label"] for r in records])
    p = np.array([r["probability"] for r in records])
    entries = []
    indexes = np.minimum((p * bins).astype(int), bins - 1)
    for i in range(bins):
        mask = indexes == i
        if mask.any():
            entries.append(
                {
                    "lower": i / bins,
                    "upper": (i + 1) / bins,
                    "n": int(mask.sum()),
                    "mean_probability": float(p[mask].mean()),
                    "observed_fraction": float(y[mask].mean()),
                }
            )
    return {
        "n": len(y),
        "brier": float(np.mean((p - y) ** 2)),
        "ece": float(
            sum(b["n"] * abs(b["mean_probability"] - b["observed_fraction"]) for b in entries)
            / len(y)
        ),
        "bins": entries,
    }


def cohort_metrics(records, threshold, min_labels=30, min_positive=5, min_negative=5):
    n = len(records)
    pos = sum(r["label"] for r in records)
    if not n:
        return {
            "status": "insufficient_evidence",
            "n": 0,
            "positive": 0,
            "metrics": None,
            "calibration": calibration([]),
        }
    m = metrics(
        np.array([r["label"] for r in records]),
        np.array([r["probability"] for r in records]),
        threshold,
    )
    return {
        "status": "ok"
        if n >= min_labels and pos >= min_positive and n - pos >= min_negative
        else "insufficient_evidence",
        "n": n,
        "positive": pos,
        "metrics": m,
        "calibration": calibration(records),
    }


class Replay:
    def __init__(
        self,
        model,
        model_id,
        threshold,
        start,
        end,
        *,
        interval_minutes=250,
        model_version="1",
        observer=None,
        window_count=500,
        window_hours=8,
    ):
        self.model = model
        self.model_id = model_id
        self.model_version = model_version
        self.observer = observer
        self.threshold = threshold
        self.start = pd.Timestamp(start)
        self.end = pd.Timestamp(end)
        if (
            pd.isna(self.start)
            or pd.isna(self.end)
            or self.end < self.start
            or not 0 <= threshold <= 1
            or min(interval_minutes, window_count, window_hours) <= 0
        ):
            raise ValueError("invalid replay bounds or windows")
        self.interval_minutes = interval_minutes
        self.window_count = window_count
        self.window_hours = window_hours
        self.clock = VirtualClock()
        self.predictions = {}
        self.received = {}
        self.ledger = []
        self.snapshots = []
        self.missing = set()
        self.observed = []
        self._ran = False

    def log(self, kind, **data):
        self.ledger.append({"kind": kind, "simulated_time": self.clock.now.isoformat(), **data})

    def run(self, transactions, labels):
        """Predictor is only given FEATURES; labels are isolated in a separate queue."""
        if self._ran:
            raise ValueError("replay is single-use")
        self._ran = True
        queue = []
        seq = 0
        ids = set()
        for row in transactions.to_dict("records"):
            tid = row["transaction_id"]
            when = pd.Timestamp(row["timestamp"])
            if not isinstance(tid, str) or not tid or pd.isna(when):
                raise ValueError("invalid transaction identifier or timestamp")
            if tid in ids:
                raise ValueError(f"duplicate transaction {tid}")
            ids.add(tid)
            if self.start <= when <= self.end:
                heapq.heappush(queue, (when, 0, tid, seq, row))
                seq += 1
        active_ids = {entry[2] for entry in queue}
        event_times = transactions.set_index("transaction_id")["timestamp"].to_dict()
        seen = set()
        for label in labels.to_dict("records"):
            tid = label["transaction_id"]
            if tid not in ids:
                raise ValueError(f"label without transaction {tid}")
            if tid in seen:
                raise ValueError(f"duplicate label {tid}")
            seen.add(tid)
            when = label["label_available_at"]
            if pd.isna(when):
                self.missing.add(tid)
                continue
            when = pd.Timestamp(when)
            event_time = event_times[tid]
            if when < event_time:
                raise ValueError(f"label precedes transaction {tid}")
            if tid in active_ids and self.start <= when <= self.end:
                heapq.heappush(queue, (when, 1, tid, seq, label))
                seq += 1
        if seen != ids:
            raise ValueError("every transaction requires a label event or explicit missing marker")
        at = self.start
        while at <= self.end:
            heapq.heappush(queue, (at, 2, "", seq, None))
            seq += 1
            at += pd.Timedelta(minutes=self.interval_minutes)
        if not queue or not any(x[1] == 0 for x in queue):
            raise ValueError("no transactions in replay interval")
        self.clock.advance(self.start)
        self.log("experiment_start")
        self.log("model_loaded", model_id=self.model_id, model_version=self.model_version)
        while queue:
            when, priority, tid, _, payload = heapq.heappop(queue)
            self.clock.advance(when)
            if priority == 0:
                self.log("transaction", transaction_id=tid, event_time=when.isoformat())
                row = {k: payload[k] for k in FEATURES}
                start = time.perf_counter()
                probability = float(
                    self.model.predict_proba(pd.DataFrame([row], columns=FEATURES))[0, 1]
                )
                latency = time.perf_counter() - start
                if not np.isfinite(probability) or not 0 <= probability <= 1:
                    raise ValueError(f"invalid predicted probability for {tid}")
                rec = {
                    "transaction_id": tid,
                    "event_time": when,
                    "prediction_time": self.clock.now,
                    "model_id": self.model_id,
                    "model_version": self.model_version,
                    "probability": probability,
                    "threshold": self.threshold,
                    "predicted_class": int(probability >= self.threshold),
                    "latency_seconds": latency,
                    "features": row,
                }
                self.predictions[tid] = rec
                self.observed.append(rec)
                if self.observer is not None:
                    self.observer.on_prediction(rec)
                self.log("prediction", transaction_id=tid, probability=probability)
            elif priority == 1:
                if tid not in self.predictions:
                    raise ValueError(f"label before prediction {tid}")
                if payload["fraud"] not in (0, 1):
                    raise ValueError(f"invalid label {tid}")
                self.received[tid] = {
                    **self.predictions[tid],
                    "label": int(payload["fraud"]),
                    "label_time": when,
                }
                if self.observer is not None:
                    self.observer.on_label(self.received[tid])
                self.log("label_arrival", transaction_id=tid, label=int(payload["fraud"]))
            else:
                self.snapshots.append(self.snapshot())
                if self.observer is not None:
                    self.observer.on_snapshot(self.clock.now)
                self.log("snapshot", index=len(self.snapshots) - 1)
        self.clock.advance(self.end)
        if not self.snapshots or self.snapshots[-1]["evaluation_time"] != self.end.isoformat():
            self.snapshots.append(self.snapshot())
            if self.observer is not None:
                self.observer.on_snapshot(self.clock.now)
            self.log("snapshot", index=len(self.snapshots) - 1)
        self.log("experiment_end")
        return self

    def snapshot(self):
        now = self.clock.now
        count = self.observed[-self.window_count :]
        time_window = [
            x
            for x in self.observed
            if x["event_time"] > now - pd.Timedelta(hours=self.window_hours)
        ]

        def window(items):
            probs = [x["probability"] for x in items]
            times = [x["latency_seconds"] for x in items]
            features = {
                k: {
                    "missing_rate": float(np.mean([pd.isna(x["features"][k]) for x in items]))
                    if items
                    else None,
                    "mean": (
                        float(pd.Series([x["features"][k] for x in items]).dropna().mean())
                        if k in NUMERIC and any(pd.notna(x["features"][k]) for x in items)
                        else None
                    ),
                    "counts": pd.Series([x["features"][k] for x in items]).value_counts().to_dict()
                    if k in CATEGORICAL and items
                    else {},
                }
                for k in FEATURES
            }
            return {
                "n": len(items),
                "predicted_positive_rate": float(np.mean([x["predicted_class"] for x in items]))
                if items
                else None,
                "probability_mean": float(np.mean(probs)) if probs else None,
                "probability_quantiles": np.quantile(probs, [0.1, 0.5, 0.9]).tolist()
                if probs
                else [],
                "latency_mean_seconds": float(np.mean(times)) if times else None,
                "features": features,
            }

        by_event = [
            self.received[x["transaction_id"]]
            for x in count
            if x["transaction_id"] in self.received
        ]
        arrivals = sorted(
            self.received.values(), key=lambda x: (x["label_time"], x["transaction_id"])
        )[-self.window_count :]
        time_event = [
            self.received[x["transaction_id"]]
            for x in time_window
            if x["transaction_id"] in self.received
        ]
        time_arrivals = [
            x
            for x in self.received.values()
            if x["label_time"] > now - pd.Timedelta(hours=self.window_hours)
        ]
        return {
            "evaluation_time": now.isoformat(),
            "observed": len(self.observed),
            "labels_received": len(self.received),
            "labels_pending_or_missing": len(self.observed) - len(self.received),
            "event_count_window": window(count),
            "time_window": window(time_window),
            "event_cohort": cohort_metrics(by_event, self.threshold),
            "arrival_cohort": cohort_metrics(arrivals, self.threshold),
            "time_event_cohort": cohort_metrics(time_event, self.threshold),
            "time_arrival_cohort": cohort_metrics(time_arrivals, self.threshold),
        }
