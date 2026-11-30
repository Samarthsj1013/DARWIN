"""Streaming evidence aggregation and conservative incident diagnosis."""

import time
from collections import deque

import numpy as np
from sklearn.metrics import (
    average_precision_score,
    brier_score_loss,
    precision_score,
    recall_score,
    roc_auc_score,
)

from darwin.detectors import Categorical, Evidence, Numerical, Sequential, holm


class Reference:
    """Fixed or explicitly rolling references, with audited revisions."""

    def __init__(self, values, policy="fixed", maxlen=1000):
        if policy not in {"fixed", "rolling"} or len(values) == 0:
            raise ValueError("invalid reference")
        self.policy = policy
        self.maxlen = maxlen
        self.values = list(values)[-maxlen:]
        self.revision = 1

    def advance(self, values):
        if self.policy == "rolling":
            self.values = (self.values + list(values))[-self.maxlen :]
            self.revision += 1

    def reset(self, values):
        if not len(values):
            raise ValueError("reference cannot be empty")
        self.values = list(values)[-self.maxlen :]
        self.revision += 1


def diagnose(records):
    """Report hypotheses, never causal probabilities; unavailable labels remain unknown."""
    active = {r["category"] for r in records if r["state"] == "detection"}
    sufficient = any(
        r["detector"] == "metric_delta" and r["state"] != "insufficient" for r in records
    )
    if "quality" in active:
        label = "data quality issue"
    elif "feature" in active and "performance" in active and sufficient:
        label = "suspected combined shift"
    elif "performance" in active and sufficient:
        label = "suspected concept drift"
    elif "performance" in active and not sufficient:
        label = "insufficient evidence"
    elif "feature" in active:
        label = "suspected covariate shift"
    elif "prediction" in active:
        label = "prediction distribution shift"
    elif "prevalence" in active:
        label = "observed prevalence shift"
    elif not sufficient:
        label = "insufficient evidence"
    else:
        label = "no detected change"
    return {
        "classification": label,
        "supporting": [
            f"{r['detector']}:{r['signal']}" for r in records if r["state"] == "detection"
        ],
        "contradictory": (
            ["no mature performance degradation established"] if "performance" not in active else []
        ),
        "limitations": [
            "association is not causal proof",
            "delayed or missing labels can bias observed metrics",
        ],
    }


class Incidents:
    def __init__(self, confirmation=2, cooldown=2):
        if confirmation < 1 or cooldown < 1:
            raise ValueError("invalid incident policy")
        self.confirmation = confirmation
        self.cooldown = cooldown
        self.streak = 0
        self.quiet = 0
        self.active = None
        self.history = []
        self.counter = 0

    def update(self, evidence, timestamp):
        detected = any(r["state"] == "detection" for r in evidence)
        if detected:
            self.streak += 1
            self.quiet = 0
            if self.streak == 1:
                self.first = timestamp
            if self.active is None and self.streak >= self.confirmation:
                self.counter += 1
                self.active = {
                    "id": f"incident-{self.counter:04d}",
                    "first_observation": self.first,
                    "confirmed_at": timestamp,
                    "state": "ongoing",
                    "history": [],
                }
            if self.active:
                self.active["diagnosis"] = diagnose(evidence)
                self.active["affected_features"] = sorted(
                    {r["signal"] for r in evidence if r["state"] == "detection"}
                )
                self.active["severity"] = "observed"
                self.active["history"].append(
                    {
                        "time": timestamp,
                        "diagnosis": self.active["diagnosis"],
                        "evidence": [r for r in evidence if r["state"] in ("detection", "warning")],
                    }
                )
        else:
            self.streak = 0
            self.quiet += 1
            if self.active and self.quiet >= self.cooldown:
                self.active["state"] = "resolved observation"
                self.active["resolved_at"] = timestamp
                self.history.append(self.active)
                self.active = None
        return self.active


class Monitor:
    """Consumes only arrived predictions and labels, never scenario truth."""

    def __init__(
        self,
        reference_features,
        reference_predictions,
        reference_labels,
        threshold,
        *,
        window=500,
        confirmation=2,
        cooldown=2,
        reference_policy="fixed",
        alpha=0.01,
        minimum=100,
        min_ks=0.10,
        min_psi=0.20,
        min_wasserstein=0.30,
        min_js=0.10,
    ):
        if not 0 < alpha < 1 or minimum < 2:
            raise ValueError("invalid detector configuration")
        self.alpha = alpha
        self.minimum = minimum
        self.window = window
        self.threshold = threshold
        self.events = deque(maxlen=window)
        self.labels = deque(maxlen=window)
        self.ref = Reference(reference_features, reference_policy, maxlen=len(reference_features))
        self.ref_pred = list(reference_predictions)
        self.ref_labels = list(reference_labels)
        self.detectors = {
            k: Numerical(
                k,
                minimum=minimum,
                alpha=alpha,
                min_ks=min_ks,
                min_psi=min_psi,
                min_wasserstein=min_wasserstein,
                min_js=min_js,
            ).fit([x[k] for x in self.ref.values])
            for k in ("amount", "frequency", "device_familiarity")
        }
        self.detectors["probability"] = Numerical(
            "probability",
            category="prediction",
            minimum=minimum,
            alpha=alpha,
            min_ks=min_ks,
            min_psi=min_psi,
            min_wasserstein=min_wasserstein,
            min_js=min_js,
        ).fit(self.ref_pred)
        self.categories = {
            k: Categorical(k, minimum=minimum, alpha=alpha, min_js=min_js).fit(
                [x[k] for x in self.ref.values]
            )
            for k in ("merchant", "channel", "region")
        }
        self.sequential = {
            "adwin_probability": Sequential("adwin", "probability"),
            "page_hinkley_probability": Sequential(
                "page_hinkley", "probability", config={"threshold": 15.0}
            ),
            "adwin_brier": Sequential("adwin", "brier", category="performance"),
            "ddm_error": Sequential("ddm", "error", category="performance"),
        }
        self.pending = []
        self.observations = []
        self.decisions = []
        self.elapsed_seconds = 0.0
        self.reference_lineage = {"policy": reference_policy, "revision": 1}
        self.incidents = Incidents(confirmation, cooldown)

    def reset_reference(self, features, predictions, labels, *, advance=False):
        """Explicit reference replacement/rolling update; never uses scenario boundaries."""
        if (
            not len(features)
            or len(features) != len(predictions)
            or len(labels) != len(predictions)
        ):
            raise ValueError("reference features, predictions and labels must align")
        if advance:
            if self.ref.policy != "rolling":
                raise ValueError("rolling advance requires rolling policy")
            self.ref.advance(features)
            self.ref_pred = (self.ref_pred + list(predictions))[-self.ref.maxlen :]
            self.ref_labels = (self.ref_labels + list(labels))[-self.ref.maxlen :]
        else:
            self.ref.reset(features)
            self.ref_pred = list(predictions)[-self.ref.maxlen :]
            self.ref_labels = list(labels)[-self.ref.maxlen :]
        for key, detector in self.detectors.items():
            detector.fit(
                self.ref_pred if key == "probability" else [x[key] for x in self.ref.values]
            )
        for key, detector in self.categories.items():
            detector.fit([x[key] for x in self.ref.values])
        self.reference_lineage = {
            "policy": self.ref.policy,
            "revision": self.ref.revision,
            "update": "explicit rolling" if advance else "explicit reset",
        }

    def on_prediction(self, record):
        started = time.perf_counter()
        self.events.append(record)
        for name in ("adwin_probability", "page_hinkley_probability"):
            r = (
                self.sequential[name]
                .update(record["probability"], record["prediction_time"].isoformat())
                .record()
            )
            if r["state"] != "normal":
                self.pending.append(r)
        self.elapsed_seconds += time.perf_counter() - started

    def on_label(self, record):
        started = time.perf_counter()
        self.labels.append(record)
        error = int(record["predicted_class"] != record["label"])
        brier = (record["probability"] - record["label"]) ** 2
        for name, value in (("adwin_brier", brier), ("ddm_error", error)):
            r = self.sequential[name].update(value, record["label_time"].isoformat()).record()
            if r["state"] != "normal":
                self.pending.append(r)
        self.elapsed_seconds += time.perf_counter() - started

    def on_snapshot(self, now):
        started = time.perf_counter()
        stamp = now.isoformat()
        evidence = []
        if self.events:
            for key, detector in self.detectors.items():
                values = [
                    x["probability"] if key == "probability" else x["features"][key]
                    for x in self.events
                ]
                evidence.extend(v.record() for v in detector.evaluate(values, stamp))
            for key, detector in self.categories.items():
                evidence.extend(
                    v.record()
                    for v in detector.evaluate([x["features"][key] for x in self.events], stamp)
                )
        if self.events:
            for key in (
                "amount",
                "frequency",
                "device_familiarity",
                "merchant",
                "channel",
                "region",
            ):
                missing = float(
                    np.mean(
                        [
                            x["features"][key] is None
                            or (
                                isinstance(x["features"][key], float)
                                and np.isnan(x["features"][key])
                            )
                            for x in self.events
                        ]
                    )
                )
                evidence.append(
                    Evidence(
                        "missing_rate",
                        key,
                        "quality",
                        "detection"
                        if len(self.events) >= 100 and missing >= 0.05
                        else ("insufficient" if len(self.events) < 100 else "normal"),
                        len(self.ref.values),
                        len(self.events),
                        missing,
                        limitation="absolute missing-rate threshold, no reference test",
                        timestamp=stamp,
                    ).record()
                )
        tested = [i for i, r in enumerate(evidence) if r["p_value"] is not None]
        for i, adj in zip(tested, holm([evidence[i]["p_value"] for i in tested]), strict=True):
            evidence[i]["adjusted_p"] = adj
            if adj >= self.alpha:
                evidence[i]["state"] = "normal"
        evidence.extend(self.pending)
        self.pending = []
        y = np.array([x["label"] for x in self.labels])
        p = np.array([x["probability"] for x in self.labels])
        ry = np.array(self.ref_labels)
        rp = np.array(self.ref_pred)
        if len(y) < 100 or sum(y) < 10 or sum(y == 0) < 10 or len(ry) < 100 or len(set(ry)) < 2:
            evidence.append(
                Evidence(
                    "cohort_metrics",
                    "labeled_arrivals",
                    "performance",
                    "insufficient",
                    len(ry),
                    len(y),
                    limitation="requires >=100 labels and >=10 per class",
                    timestamp=stamp,
                ).record()
            )
        else:
            checks = {
                "average_precision": (
                    average_precision_score(ry, rp) - average_precision_score(y, p),
                    0.08,
                ),
                "roc_auc": (roc_auc_score(ry, rp) - roc_auc_score(y, p), 0.10),
                "recall": (
                    recall_score(ry, rp >= self.threshold, zero_division=0)
                    - recall_score(y, p >= self.threshold, zero_division=0),
                    0.15,
                ),
                "brier": (brier_score_loss(y, p) - brier_score_loss(ry, rp), 0.04),
            }
            checks["precision"] = (
                precision_score(ry, rp >= self.threshold, zero_division=0)
                - precision_score(y, p >= self.threshold, zero_division=0),
                0.15,
            )
            checks["error_rate"] = (
                float(np.mean((p >= self.threshold) != y) - np.mean((rp >= self.threshold) != ry)),
                0.10,
            )
            for key, (effect, limit) in checks.items():
                evidence.append(
                    Evidence(
                        "metric_delta",
                        key,
                        "performance",
                        "detection" if effect >= limit else "normal",
                        len(ry),
                        len(y),
                        float(effect),
                        limitation="arrival cohorts; no significance test; not causal",
                        timestamp=stamp,
                    ).record()
                )
            change = float(y.mean() - ry.mean())
            evidence.append(
                Evidence(
                    "prevalence_delta",
                    "fraud",
                    "prevalence",
                    "detection" if abs(change) >= 0.03 else "normal",
                    len(ry),
                    len(y),
                    change,
                    limitation="observed labels may be selectively delayed",
                    timestamp=stamp,
                ).record()
            )
        if self.events and len(self.events) >= 100:
            rate = float(np.mean([x["predicted_class"] for x in self.events]))
            reference_rate = float(np.mean(np.asarray(self.ref_pred) >= self.threshold))
            evidence.append(
                Evidence(
                    "positive_rate_delta",
                    "predicted_positive_rate",
                    "prediction",
                    "detection" if abs(rate - reference_rate) >= 0.10 else "normal",
                    len(self.ref_pred),
                    len(self.events),
                    rate - reference_rate,
                    limitation="absolute change; not a statistical test",
                    timestamp=stamp,
                ).record()
            )
        event_start = self.events[0]["event_time"].isoformat() if self.events else None
        for item in evidence:
            item["reference_window"] = dict(self.reference_lineage)
            item["current_window"] = {
                "end": stamp,
                "event_start": event_start,
                "labels_follow": "arrival order",
            }
        self.observations.extend(evidence)
        self.incidents.update(evidence, stamp)
        result = {
            "time": stamp,
            "diagnosis": diagnose(evidence),
            "evidence": evidence,
            "active_incident": self.incidents.active["id"] if self.incidents.active else None,
        }
        self.decisions.append(result)
        self.elapsed_seconds += time.perf_counter() - started
        return result
