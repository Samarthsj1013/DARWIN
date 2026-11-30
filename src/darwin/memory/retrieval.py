"""Transparent retrieval and bounded candidate prioritization; not model validation."""

import math
from dataclasses import dataclass

from darwin.adaptation.contracts import timestamp, validate_request
from darwin.memory.fingerprint import Fingerprint, distance


@dataclass(frozen=True)
class RetrievalPolicy:
    scales: dict[str, float]
    max_distance: float = 1.0
    minimum_overlap: float = 0.7
    max_age_days: float = 90.0
    minimum_labels: int = 100
    min_positive: int = 5
    method: str = "euclidean"
    cost_weight: float = 0.0
    max_neighbours: int = 10
    use_similarity: bool = True
    use_quality_weighting: bool = True
    include_negative: bool = True
    deterioration_weight: float = 1.0


def retrieve(store, stream, decision, current, policy):
    decision = timestamp(decision)
    if timestamp(current.cutoff) > decision:
        raise ValueError("current fingerprint cutoff follows decision")
    accepted, rejected = [], []
    for experience in store.as_of(stream, decision):
        f = experience["fingerprint"]
        f["schema"] = tuple(f["schema"])
        prior = Fingerprint(**f)
        value, overlap, reason = distance(
            current,
            prior,
            policy.scales,
            minimum_overlap=policy.minimum_overlap,
            method=policy.method,
        )
        age = (decision - timestamp(experience["decision"])).total_seconds() / 86400
        comparisons = [x for x in experience["outcomes"] if x["kind"] == "comparison"]
        retrospectives = [x for x in experience["outcomes"] if x["kind"] == "retrospective"]
        if reason is None and age > policy.max_age_days:
            reason = "stale experience"
        if reason is None and policy.use_similarity and value > policy.max_distance:
            reason = "distance exceeds threshold"
        if reason is None and not comparisons:
            reason = "comparison outcome unavailable"
        if reason is None:
            outcome = comparisons[-1]["payload"]
            if outcome.get("phase5_status") in {
                "failed execution",
                "budget exceeded",
                "insufficient evidence",
                "incompatible model or data",
            }:
                reason = "failed or unevaluated candidate"
            elif (
                outcome.get("n", 0) < policy.minimum_labels
                or outcome.get("positive", 0) < policy.min_positive
                or outcome.get("negative", 0) < policy.min_positive
            ):
                reason = "weak comparison evidence"
            elif not isinstance(outcome.get("improvement"), (float, int)) or not math.isfinite(
                outcome["improvement"]
            ):
                reason = "missing or invalid improvement"
            elif not policy.include_negative and (
                outcome["improvement"] < 0
                or any(
                    isinstance(event["payload"].get("improvement"), (int, float))
                    and event["payload"]["improvement"] < 0
                    for event in retrospectives
                )
            ):
                reason = "negative experience excluded by ablation"
        item = {"id": experience["id"], "distance": value, "coverage": overlap, "reason": reason}
        if reason:
            rejected.append(item)
        else:
            retrospective = (
                retrospectives[-1]["payload"].get("improvement") if retrospectives else None
            )
            if not isinstance(retrospective, (int, float)) or not math.isfinite(retrospective):
                retrospective = None
            item.update(
                experience=experience,
                outcome=outcome,
                retrospective_improvement=retrospective,
                age_days=age,
            )
            accepted.append(item)
    accepted.sort(
        key=lambda x: (
            x["distance"] if policy.use_similarity else 0.0,
            x["experience"]["decision"],
            x["experience"]["metadata"].get("strategy", ""),
            x["id"],
        )
    )
    return {
        "as_of": decision.isoformat(),
        "fingerprint_cutoff": current.cutoff,
        "stream": stream,
        "accepted": accepted[: policy.max_neighbours],
        "rejected": rejected,
        "truncated": max(0, len(accepted) - policy.max_neighbours),
    }


def rank(request, retrieval, baseline_order, budget, policy):
    """Prioritize only; each generated candidate still requires Phase 5 validation."""
    status, reason = validate_request(request)
    if status != "eligible for controlled candidate evaluation":
        return {"status": status, "reason": reason, "order": [], "skipped": []}
    if budget < 0:
        raise ValueError("negative budget")
    order = [
        s
        for s in baseline_order
        if s in request.permitted_strategies and s not in {"none", "historical_reuse"}
    ]
    if len(order) != len(set(order)):
        raise ValueError("duplicate candidate strategies")
    records = retrieval["accepted"]
    if records:
        if not retrieval.get("as_of") or not retrieval.get("fingerprint_cutoff"):
            raise ValueError("retrieval must include as-of and fingerprint cutoffs")
        if timestamp(retrieval["as_of"]) > timestamp(request.requested_at) or timestamp(
            retrieval["fingerprint_cutoff"]
        ) > timestamp(request.requested_at):
            raise ValueError("retrieval or fingerprint follows request time")
    scores, contributions = {}, {}
    for strategy in order:
        selected = [r for r in records if r["experience"]["metadata"].get("strategy") == strategy]
        terms = []
        for row in selected:
            outcome = row["outcome"]
            quality = (
                min(1.0, outcome["n"] / 1000) * min(1.0, outcome["positive"] / 50)
                if policy.use_quality_weighting
                else 1.0
            )
            separation = row["distance"] if policy.use_similarity else 0.0
            weight = quality / (1 + separation + row["age_days"] / max(policy.max_age_days, 1))
            cost = outcome.get("training_seconds", 0)
            if not isinstance(cost, (int, float)) or not math.isfinite(cost) or cost < 0:
                continue
            later = row.get("retrospective_improvement")
            deterioration = max(0.0, outcome["improvement"] - later) if later is not None else 0.0
            terms.append(
                {
                    "id": row["id"],
                    "weight": weight,
                    "value": outcome["improvement"]
                    - policy.cost_weight * cost
                    - policy.deterioration_weight * deterioration,
                    "retrospective_improvement": later,
                    "deterioration": deterioration,
                }
            )
        if terms and sum(t["weight"] for t in terms):
            scores[strategy] = sum(t["weight"] * t["value"] for t in terms) / sum(
                t["weight"] for t in terms
            )
        contributions[strategy] = terms
    # Contradictory evidence is a reason to retain the memory-free ordering.
    conflict = any(
        any(t["value"] > 0 for t in terms) and any(t["value"] < 0 for t in terms)
        for terms in contributions.values()
    )
    fallback = not scores or conflict or max(scores.values()) <= 0
    if not fallback:
        order.sort(key=lambda s: (-scores.get(s, float("-inf")), s))
    return {
        "status": "memory-free fallback" if fallback else "memory-assisted prioritization",
        "reason": "conflicting outcomes"
        if conflict
        else ("no supportive experience" if fallback else None),
        "order": order[:budget],
        "skipped": [{"strategy": s, "reason": "candidate budget"} for s in order[budget:]],
        "scores": scores,
        "contributions": contributions,
        "requires_independent_validation": True,
    }
