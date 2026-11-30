"""Match drift alarms to oracle episodes only after runtime monitoring has finished."""

import numpy as np
import pandas as pd


def match_episodes(onsets, alerts, end, horizon=1000):
    """Earliest unmatched alarm inside [onset, min(next onset, onset+horizon)]."""
    starts = sorted(int(x) for x in onsets)
    alarms = sorted(int(x) for x in alerts)
    used = set()
    matches = []
    for j, start in enumerate(starts):
        limit = min(end, start + horizon, starts[j + 1] - 1 if j + 1 < len(starts) else end)
        eligible = [(i, a) for i, a in enumerate(alarms) if i not in used and start <= a <= limit]
        if eligible:
            i, a = eligible[0]
            used.add(i)
            matches.append({"onset": start, "alarm": a, "delay_transactions": a - start})
        else:
            matches.append({"onset": start, "alarm": None, "delay_transactions": None})
    false = []
    duplicates = []
    for i, a in enumerate(alarms):
        if i in used:
            continue
        if any(
            m["alarm"] is not None and m["onset"] <= a <= min(end, m["onset"] + horizon)
            for m in matches
        ):
            duplicates.append(a)
        else:
            false.append(a)
    tp = len(used)
    miss = len(starts) - tp
    fp = len(false)
    return {
        "episodes": len(starts),
        "detected": tp,
        "missed": miss,
        "false_alarms": fp,
        "duplicates": len(duplicates),
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + miss) if tp + miss else None,
        "f1": 2 * tp / (2 * tp + fp + miss) if 2 * tp + fp + miss else None,
        "matches": matches,
        "false_per_1000": 1000 * fp / (end + 1) if end >= 0 else None,
    }


def episodes(oracle):
    strength = np.asarray(oracle["strength"])
    active = strength > 0
    return np.flatnonzero(active & np.r_[True, ~active[:-1]]).tolist()


def timestamp_to_index(timestamp, start):
    return int((pd.Timestamp(timestamp) - pd.Timestamp(start)).total_seconds() // 60)
