# Global model explanations

`global_summary` aggregates mean absolute and mean signed local contributions and positive fractions over supplied observations. The model ID, method, scale and reference fingerprint must match across records. Rankings describe the supplied cohort, not causal influence; probability and log-odds rankings are not directly comparable. The current implementation does not compute permutation importance, uncertainty intervals, or evidence that ranking changes detect concept drift.
