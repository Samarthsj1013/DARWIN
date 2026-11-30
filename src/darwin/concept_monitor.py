"""Experimental label-arrival supervision, separate from unsupervised evidence."""

import numpy as np
from scipy.stats import fisher_exact

from darwin.detectors import Sequential
from darwin.reliability import ReliabilityMonitor, mature_cohort


def loss_signals(label, probability, threshold):
    """Losses for one already observed label and its original prediction."""
    if label not in (0, 1) or not 0 <= probability <= 1 or not 0 <= threshold <= 1:
        raise ValueError("invalid label, probability or threshold")
    p = float(np.clip(probability, 1e-12, 1 - 1e-12))
    residual = label - probability
    error = int((probability >= threshold) != bool(label))
    return {
        "signed_residual": residual,
        "absolute_residual": abs(residual),
        "brier": residual**2,
        "log_loss": float(-(label * np.log(p) + (1 - label) * np.log1p(-p))),
        "error": error,
        "fraud_error": error if label else None,
        "legitimate_error": error if not label else None,
    }


def conditional_comparison(
    reference, current, minimum_bin=100, minimum_positive=20, alpha=0.01, min_effect=0.08
):
    """Two reference-score strata, Bonferroni-corrected Fisher tests; no causal claim."""
    if not reference or not current:
        return {"status": "insufficient", "bins": [], "changed": False}
    boundary = float(np.median([r["probability"] for r in reference]))
    bins = []
    for high in (False, True):
        ref = [r for r in reference if (r["probability"] >= boundary) == high]
        cur = [r for r in current if (r["probability"] >= boundary) == high]
        rp = sum(r["label"] for r in ref)
        cp = sum(r["label"] for r in cur)
        if min(len(ref), len(cur)) < minimum_bin:
            bins.append(
                {
                    "high": high,
                    "status": "insufficient",
                    "reference_n": len(ref),
                    "current_n": len(cur),
                }
            )
            continue
        delta = cp / len(cur) - rp / len(ref)
        p = float(fisher_exact([[rp, len(ref) - rp], [cp, len(cur) - cp]]).pvalue)
        bins.append(
            {
                "high": high,
                "status": "adequate",
                "reference_n": len(ref),
                "current_n": len(cur),
                "reference_positive": rp,
                "current_positive": cp,
                "difference": delta,
                "p_value": p,
                "adjusted_p": min(1.0, 2 * p),
                "changed": 2 * p <= alpha and abs(delta) >= min_effect,
            }
        )
    adequate = (
        len(reference) >= 2 * minimum_bin
        and len(current) >= 2 * minimum_bin
        and sum(r["label"] for r in reference) >= minimum_positive
        and sum(r["label"] for r in current) >= minimum_positive
        and all(b["status"] == "adequate" for b in bins)
    )
    return {
        "status": "adequate" if adequate else "insufficient",
        "boundary": boundary,
        "bins": bins,
        "changed": adequate and any(b.get("changed", False) for b in bins),
    }


class DualMonitor(ReliabilityMonitor):
    """Phase 4.5 observer plus independent research-only supervised channel."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.threshold = args[4]
        self.original_predictions = {}
        self.supervised_signals = []
        self.loss_adwin = Sequential("adwin", "brier", "performance")
        self.loss_alerts = []
        self.conditional_alerts = []
        self.conditional_streak = 0
        self.states["dual"] = {
            "streak": 0,
            "first": None,
            "active": None,
            "quiet": 0,
            "incidents": [],
        }

    def on_prediction(self, record):
        super().on_prediction(record)
        self.original_predictions[record["transaction_id"]] = {
            k: record[k] for k in ("probability", "threshold", "model_id", "model_version")
        }

    def on_label(self, record):
        saved = self.original_predictions.get(record["transaction_id"])
        if saved is None:
            raise ValueError("label before prediction")
        if any(record[k] != v for k, v in saved.items()):
            raise ValueError("label does not match original prediction")
        super().on_label(record)
        signals = loss_signals(record["label"], saved["probability"], saved["threshold"])
        self.supervised_signals.append(signals)
        ev = self.loss_adwin.update(signals["brier"], record["label_time"].isoformat())
        if ev.state == "detection":
            self.loss_alerts.append(record["label_time"].isoformat())

    def on_snapshot(self, now):
        d = super().on_snapshot(now)
        cohort, labeled = mature_cohort(self.events, self.arrived, now, **self.config["maturity"])
        ready = (
            cohort["status"] == "mature_enough" and d["maturity"]["reference_status"] == "adequate"
        )
        conditional = (
            conditional_comparison(self.ref, labeled)
            if ready
            else {"status": "insufficient", "bins": [], "changed": False}
        )
        hit = conditional["changed"]
        self.conditional_streak = self.conditional_streak + 1 if hit else 0
        state = self.states["dual"]
        cov = self.states["family"]
        # Family and supervised channels are independent: either may start an incident.
        candidate = bool(d["candidates"]["family"] or hit)
        if candidate:
            if state["streak"] == 0:
                state["first"] = now.isoformat()
            state["streak"] += 1
            state["quiet"] = 0
            supervised_confirmed = self.conditional_streak >= 3
            cov_confirmed = cov["active"] is not None
            if state["active"] is None and (supervised_confirmed or cov_confirmed):
                first = state["first"]
                if cov_confirmed and not supervised_confirmed:
                    first = cov["active"]["first_observation"]
                state["active"] = {
                    "first_observation": first,
                    "confirmed_at": now.isoformat(),
                    "label_dependent_trigger": supervised_confirmed and not cov_confirmed,
                }
                state["incidents"].append(state["active"])
        else:
            state["streak"] = 0
            state["quiet"] += 1
            if state["active"] is not None and state["quiet"] >= self.config["quiet_to_resolve"]:
                state["active"]["resolved_at"] = now.isoformat()
                state["active"] = None
        # Descriptive tags are not causal probabilities or an adaptation decision.
        tags = []
        if conditional["changed"]:
            tags.append("possible conditional relationship change")
        if d["performance"]["degraded"]:
            tags.append("observed performance degradation")
        if conditional["changed"] and d["performance"]["persistent_degradation"]:
            tags.append("suspected concept drift")
        self.conditional_alerts.append(
            {"time": now.isoformat(), "evidence": conditional, "tags": tags}
        )
        d["supervised"] = {
            "cohort": cohort,
            "conditional": conditional,
            "tags": tags,
            "loss_adwin_alert_count": len(self.loss_alerts),
            "adaptation_assessment": d["assessments"]["family"]["assessment"],
        }
        return d
