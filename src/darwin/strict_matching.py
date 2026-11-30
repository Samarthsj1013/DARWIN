"""Strict incident-to-episode matching; scenario truth is evaluation-only."""

import pandas as pd


def strict_match(onsets, incidents, end, horizon=1000, label_arrivals=None):
    """Require candidate evidence AND confirmation to begin after the episode onset."""
    starts = sorted(onsets)
    used = set()
    matches = []
    preexisting = []
    late = []
    duplicates = []
    for j, onset in enumerate(starts):
        upper = min(end, onset + horizon, starts[j + 1] - 1 if j + 1 < len(starts) else end)
        candidates = [
            (i, x)
            for i, x in enumerate(incidents)
            if i not in used and onset <= x["first_index"] <= x["confirmation_index"] <= upper
        ]
        overlaps = [
            i
            for i, x in enumerate(incidents)
            if x["first_index"] < onset <= x["confirmation_index"] <= upper
        ]
        preexisting.extend(i for i in overlaps if i not in preexisting)
        arr = [
            entry["arrival"]
            for entry in (label_arrivals or [])
            if onset <= entry["event"] <= upper and onset <= entry["arrival"] <= end
        ]
        first_label = min(arr) if arr else None
        if candidates:
            i, x = min(candidates, key=lambda item: item[1]["confirmation_index"])
            used.add(i)
            matches.append(
                {
                    "onset": onset,
                    "first_evidence": x["first_index"],
                    "confirmation": x["confirmation_index"],
                    "delay": x["confirmation_index"] - onset,
                    "first_postchange_label": first_label,
                    "delay_from_first_label": (x["confirmation_index"] - first_label)
                    if first_label is not None and x.get("label_dependent_trigger")
                    else None,
                }
            )
        else:
            matches.append(
                {
                    "onset": onset,
                    "first_evidence": None,
                    "confirmation": None,
                    "delay": None,
                    "first_postchange_label": first_label,
                    "delay_from_first_label": None,
                }
            )
    for i, x in enumerate(incidents):
        if i in used or i in preexisting:
            continue
        if any(
            m["confirmation"] is not None
            and m["onset"] <= x["first_index"] <= min(end, m["onset"] + horizon)
            for m in matches
        ):
            duplicates.append(i)
        elif any(
            x["first_index"] >= onset and x["confirmation_index"] > onset + horizon
            for onset in starts
        ):
            late.append(i)
    unmatched = [
        i
        for i in range(len(incidents))
        if i not in used and i not in preexisting and i not in late and i not in duplicates
    ]
    return {
        "episodes": len(starts),
        "matched": len(used),
        "missed": len(starts) - len(used),
        "overlapping_preonset": len(preexisting),
        "preonset_confirmed": sum(x["confirmation_index"] < starts[0] for x in incidents)
        if starts
        else 0,
        "late": len(late),
        "duplicates": len(duplicates),
        "unmatched": len(unmatched),
        "matches": matches,
    }


def incident_indices(records, start):
    result = []
    for r in records:

        def idx(value):
            return int((pd.Timestamp(value) - pd.Timestamp(start)).total_seconds() // 60)

        result.append(
            {
                "first_index": idx(r["first_observation"]),
                "confirmation_index": idx(r["confirmed_at"]),
                "label_dependent_trigger": r.get("label_dependent_trigger", False),
            }
        )
    return result
