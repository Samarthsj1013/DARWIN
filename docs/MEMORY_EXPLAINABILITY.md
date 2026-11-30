# Memory explanations

The memory evidence adapter can retain experience IDs, distance, overlap, available outcomes, rejection reasons, ranking and cost fields when present. Nested records carrying `available`, `available_at`, `ingested`, `at`, `as_of` or `timestamp` after the requested cutoff are suppressed. Retrieval should still be performed through the existing `MemoryStore.as_of` and `retrieve` paths; absence of a timestamp is not proof of historical availability. Similarity is not a probability of future success. The adapter does not infer historical successes or validation outcomes.
