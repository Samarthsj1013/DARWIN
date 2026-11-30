"""Phase 4.5 evidence families, maturity and research-only incident assessments."""

import numpy as np
import pandas as pd
from sklearn.metrics import roc_auc_score

from darwin.diagnosis import Monitor


def evidence_families(evidence):
    """Correlated methods for the same signal contribute at most one family/signal vote."""
    families = {}
    for e in evidence:
        if e["state"] != "detection":
            continue
        category = e["category"]
        family = {
            "feature": "numerical"
            if e["signal"] in {"amount", "frequency", "device_familiarity"}
            else "categorical",
            "prediction": "prediction",
            "performance": "performance",
            "prevalence": "prevalence",
            "quality": "quality",
        }.get(category, "other")
        families.setdefault(family, {}).setdefault(e["signal"], []).append(e["detector"])
    return families


def mature_cohort(
    events,
    arrived,
    now,
    horizon_hours=3,
    window=1000,
    minimum=500,
    positives=20,
    negatives=100,
    coverage=0.90,
):
    """Only event age and already-arrived labels are observable, never future availability."""
    cutoff = now - pd.Timedelta(hours=horizon_hours)
    eligible = [e for e in events if e["event_time"] <= cutoff][-window:]
    labeled = [
        arrived[e["transaction_id"]]
        for e in eligible
        if e["transaction_id"] in arrived
        and arrived[e["transaction_id"]]["label_time"]
        <= e["event_time"] + pd.Timedelta(hours=horizon_hours)
    ]
    pos = sum(x["label"] for x in labeled)
    neg = len(labeled) - pos
    observed = len(labeled) / len(eligible) if eligible else 0.0
    enough = (
        len(labeled) >= minimum and pos >= positives and neg >= negatives and observed >= coverage
    )
    return {
        "status": "mature_enough" if enough else "incomplete_or_insufficient",
        "eligible_events": len(eligible),
        "observed_labels": len(labeled),
        "positive": pos,
        "negative": neg,
        "coverage": observed,
        "horizon_hours": horizon_hours,
        "observation_state": "all_observed_within_horizon"
        if eligible and len(labeled) == len(eligible)
        else "partial_within_horizon",
        "unobserved_within_horizon": len(eligible) - len(labeled),
    }, labeled


def assess(families, performance, maturity, confirmed=False):
    """Conservative tags and eligibility, without simulator truth or causal probabilities."""
    tags = []
    support = []
    contradict = []
    feature = bool(families.get("numerical") or families.get("categorical"))
    pred = bool(families.get("prediction"))
    quality = bool(families.get("quality"))
    if feature:
        tags.append("observed feature distribution change")
    if pred:
        tags.append("observed prediction distribution change")
    if quality:
        tags.append("data quality anomaly")
    if families.get("prevalence"):
        tags.append("observed prevalence change")
    if "brier" in families.get("performance", {}):
        tags.append("observed Brier loss increase; calibration cause unproven")
    if maturity["status"] != "mature_enough":
        tags.append("insufficient evidence")
        contradict.append("label cohort incomplete or too few class examples")
    if performance.get("degraded"):
        tags.append("observed performance degradation")
        support.append("mature event-time AUC deterioration")
    else:
        contradict.append("no adequately supported performance deterioration")
    if quality:
        action = "data quality remediation required"
    elif maturity["status"] != "mature_enough":
        action = "insufficient evidence"
    elif confirmed and performance.get("persistent_degradation"):
        action = "adaptation investigation eligible"
    else:
        action = "continue monitoring"
    return {
        "tags": tags,
        "assessment": action,
        "supporting": support,
        "contradictory": contradict,
        "alternatives": [
            "sampling variation",
            "prevalence change",
            "label selection",
            "calibration or input shift",
        ],
        "note": "research recommendation only; no retraining or causal probability",
    }


class ReliabilityMonitor:
    """Matched Phase 4 and revised observers: no hidden schedule or future-label inputs."""

    def __init__(
        self,
        reference_features,
        reference_predictions,
        reference_labels,
        reference_records,
        threshold,
        config,
        reference_coverage=1.0,
    ):
        self.original = Monitor(
            reference_features,
            reference_predictions,
            reference_labels,
            threshold,
            window=500,
            confirmation=2,
            cooldown=2,
        )
        self.config = config
        self.events = []
        self.arrived = {}
        self.ref = reference_records
        self.reference_coverage = reference_coverage
        self.decisions = []
        self.states = {
            name: {"streak": 0, "first": None, "active": None, "quiet": 0, "incidents": []}
            for name in ("single", "family", "persistent")
        }
        self.performance_streak = 0

    def on_prediction(self, record):
        self.original.on_prediction(record)
        self.events.append(record)

    def on_label(self, record):
        self.original.on_label(record)
        self.arrived[record["transaction_id"]] = record

    def on_snapshot(self, now):
        original = self.original.on_snapshot(now)
        evidence = original["evidence"]
        families = evidence_families(evidence)
        cohort, labeled = mature_cohort(self.events, self.arrived, now, **self.config["maturity"])
        reference = self.ref
        if (
            len(reference) < self.config["maturity"]["minimum"]
            or sum(r["label"] for r in reference) < self.config["maturity"]["positives"]
            or sum(not r["label"] for r in reference) < self.config["maturity"]["negatives"]
            or self.reference_coverage < self.config["maturity"]["coverage"]
        ):
            cohort["reference_status"] = "insufficient"
            cohort["status"] = "incomplete_or_insufficient"
        else:
            cohort["reference_status"] = "adequate"
        degraded = False
        effect = None
        if (
            cohort["status"] == "mature_enough"
            and len(reference) >= self.config["maturity"]["minimum"]
            and sum(r["label"] for r in reference) >= self.config["maturity"]["positives"]
        ):
            y = np.array([r["label"] for r in labeled])
            p = np.array([r["probability"] for r in labeled])
            ry = np.array([r["label"] for r in reference])
            rp = np.array([r["probability"] for r in reference])
            if len(set(y)) == 2 and len(set(ry)) == 2:
                effect = float(roc_auc_score(ry, rp) - roc_auc_score(y, p))
                degraded = effect >= self.config["auc_drop"]
        self.performance_streak = self.performance_streak + 1 if degraded else 0
        performance = {
            "degraded": degraded,
            "auc_drop": effect,
            "persistent_degradation": self.performance_streak
            >= self.config["performance_persistence"],
        }
        # Deduplicate correlated methods: feature confirmation requires one corrected KS per signal.
        feature_ks = [
            e
            for e in evidence
            if e["detector"] == "ks"
            and e["category"] == "feature"
            and e["state"] == "detection"
            and e["effect"] >= self.config["min_feature_effect"]
        ]
        quality = bool(families.get("quality"))
        pred = bool(families.get("prediction"))
        candidates = {
            "single": bool(feature_ks),
            "family": bool(feature_ks) or quality or performance["persistent_degradation"],
            "persistent": bool(feature_ks)
            or quality
            or performance["persistent_degradation"]
            or (pred and bool(feature_ks)),
        }
        confirmations = self.config["confirmations"]
        base_assessment = assess(families, performance, cohort, confirmed=True)
        for name, hit in candidates.items():
            state = self.states[name]
            if hit:
                if state["streak"] == 0:
                    state["first"] = now.isoformat()
                state["streak"] += 1
                state["quiet"] = 0
                if state["active"] is None and state["streak"] >= confirmations[name]:
                    state["active"] = {
                        "first_observation": state["first"],
                        "confirmed_at": now.isoformat(),
                        "family": name,
                        "assessment": base_assessment,
                        "label_dependent_trigger": bool(performance["persistent_degradation"]),
                        "assessment_history": [],
                    }
                    state["incidents"].append(state["active"])
                if state["active"] is not None:
                    state["active"]["assessment"] = base_assessment
                    state["active"]["assessment_history"].append(
                        {"time": now.isoformat(), "assessment": base_assessment}
                    )
            else:
                state["streak"] = 0
                state["quiet"] += 1
                if (
                    state["active"] is not None
                    and state["quiet"] >= self.config["quiet_to_resolve"]
                ):
                    state["active"]["resolved_at"] = now.isoformat()
                    state["active"] = None
        self.decisions.append(
            {
                "time": now.isoformat(),
                "families": families,
                "maturity": cohort,
                "performance": performance,
                "assessment": assess(
                    families,
                    performance,
                    cohort,
                    confirmed=any(self.states[n]["active"] is not None for n in self.states),
                ),
                "assessments": {
                    name: assess(
                        families, performance, cohort, confirmed=state["active"] is not None
                    )
                    for name, state in self.states.items()
                },
                "candidates": candidates,
            }
        )
        return self.decisions[-1]
