"""Exploratory paired block validation for a prespecified finite candidate set."""

import numpy as np
from sklearn.metrics import average_precision_score, f1_score


def validate_candidates(
    y,
    champion_scores,
    candidates,
    *,
    block_size=100,
    draws=1000,
    seed=42,
    alpha=0.05,
    min_improvement=0.005,
    champion_threshold=0.5,
    max_f1_degradation=0.05,
    min_valid_fraction=0.9,
):
    """Bonferroni-adjusted one-sided paired block intervals, on shared ordered rows.

    This is a conservative research gate, not a guarantee under arbitrary dependence or
    adaptive repeated use of the same cohort. Every supplied candidate counts in correction.
    """
    y = np.asarray(y)
    champion = np.asarray(champion_scores, dtype=float)
    n = len(y)
    if n == 0 or len(champion) != n or not np.isin(y, [0, 1]).all() or len(np.unique(y)) != 2:
        raise ValueError("binary labels and a nonempty shared cohort are required")
    if (
        block_size < 1
        or block_size > n
        or draws < 100
        or not 0 < alpha < 1
        or not 0 < min_valid_fraction <= 1
    ):
        raise ValueError("invalid bootstrap configuration")
    if not candidates:
        return {}
    scores = {}
    for name, candidate in candidates.items():
        p = np.asarray(candidate["scores"], dtype=float)
        if len(p) != n or not np.isfinite(p).all() or ((p < 0) | (p > 1)).any():
            raise ValueError("candidate scores must be aligned probabilities")
        scores[name] = p
    if not np.isfinite(champion).all() or ((champion < 0) | (champion > 1)).any():
        raise ValueError("champion scores must be finite probabilities")
    blocks = [np.arange(i, min(i + block_size, n)) for i in range(0, n, block_size)]
    if len(blocks) < 5:
        return {
            name: {"status": "insufficient evidence", "reason": "fewer than five blocks"}
            for name in scores
        }
    rng = np.random.default_rng(seed)
    samples = {name: [] for name in scores}
    for _ in range(draws):
        selected = np.concatenate(
            [blocks[i] for i in rng.integers(0, len(blocks), size=len(blocks))]
        )
        if len(np.unique(y[selected])) < 2:
            continue
        base = average_precision_score(y[selected], champion[selected])
        for name, p in scores.items():
            samples[name].append(average_precision_score(y[selected], p[selected]) - base)
    base_ap = average_precision_score(y, champion)
    base_f1 = f1_score(y, champion >= champion_threshold, zero_division=0)
    result = {}
    for name, p in scores.items():
        if len(samples[name]) < draws * min_valid_fraction:
            result[name] = {
                "status": "insufficient evidence",
                "reason": "too few valid resamples",
                "valid_draws": len(samples[name]),
            }
            continue
        diff = float(average_precision_score(y, p) - base_ap)
        lower = float(np.quantile(samples[name], alpha / len(scores)))
        threshold = candidates[name].get("threshold", 0.5)
        delta_f1 = float(f1_score(y, p >= threshold, zero_division=0) - base_f1)
        passed = lower > min_improvement and delta_f1 >= -max_f1_degradation
        result[name] = {
            "status": "passes research validation" if passed else "rejected",
            "ap_difference": diff,
            "adjusted_lower_bound": lower,
            "f1_difference": delta_f1,
            "valid_draws": len(samples[name]),
            "candidate_count_correction": len(scores),
        }
    return result
