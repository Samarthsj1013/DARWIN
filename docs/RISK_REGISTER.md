# Risk register

| Risk | Impact | Mitigation / residual uncertainty |
|---|---|---|
| Temporal or upstream feature leakage | Invalid results | Point-in-time access, disjoint windows and leakage tests; upstream anonymization provenance may remain unknown. |
| Delayed, selective or missing labels | Biased metrics and unsafe updates | Arrival-time replay, coverage and censoring, stress tests, defer promotions; selection bias may persist. |
| Sparse fraud and short public histories | Unstable metrics and weak recurrence claims | Counts, intervals, wider predeclared windows and multiple datasets; no unsupported generalization. |
| Similar drift signatures imply different concepts | Harmful memory recommendations | Confidence and OOD fallback, ablations, independent validation; no guarantee future performance persists. |
| Selection bias / feedback loops | Overstated memory value | Isolated paired counterfactual replay, log selection and costs, compare fixed selector; real causal effects remain uncertain. |
| Multiple detectors and natural seasonality | Alarm floods and wasted retraining | Calibrate on development stable intervals, control multiplicity, cooldown and alarm rates. |
| Unsafe promotion or rollback | Degraded predictions | Independent matured validation, immutable lineage, atomic activation, known-good rollback and fault tests; insufficient labels block promotion. |
| Dataset licensing, privacy and availability | Inability to reproduce or share | Verify terms, hash and access; avoid committing raw data, secrets and sensitive identifiers. |
| Resource and dependency compatibility | Installation or training failures | Verify Python 3.12 and Windows wheels in Phase 1; pin tested versions, start with minimal packages. Node/npm present does not prove frontend compatibility. |
| Misleading explanations | False causal or operational claims | Versioned model/background, sample and stability checks; SHAP is attribution, not causality. |
| Operational complexity | Fragile maintenance | Single-process replay first; add PostgreSQL, queues and distributed services only on demonstrated need. |
| Research overlap | Unsupported novelty | Systematic literature review and strong recurring-drift/model reuse baselines before claims. |

Negative adaptation and misleading retrieval may worsen performance even with a valid match: measure harm against the incumbent, test adversarial matches, and defer promotion when validation is insufficient. Phase 1 path containment is a local convenience, not a defense against hostile concurrent filesystem changes.

Synthetic baseline behavior reflects assumed distributions and fixed label delays, not banking behavior. Joblib files execute code when loaded; only trusted local artifacts may be loaded. Sample latency is batch average on this machine, not a production SLA.

The revised generator was intentionally constructed to give detectable signal, so success on it does not validate generalization. Evidence counts alone cannot ensure stable thresholds. Class weighting can make estimated probabilities poorly calibrated. The 0.5 fallback is not a safe operational decision policy.

Phase 3 cohort metrics can be biased by delayed or missing labels and scarce frauds. ECE depends on binning and sample size. Synthetic prior/intercept and concept shifts affect multiple distributions. Replay uses in-memory state, synchronous one-record inference and local files, so it is not scalable production infrastructure.

Repeated overlapping detector windows can produce dependent alarms and inflated sequential false positives even after Holm correction. Heuristic incident and diagnosis thresholds can misclassify scenarios; fixed references can become stale, and rolling updates can absorb drift. Benchmark rates from synthetic labels and a finite detection tolerance do not establish real-world false-alarm performance.

Phase 4.5 residual risks: repeated and overlapping tests do not provide sequential false-alarm control; delayed or selective labels can bias even equal-horizon cohorts; small synthetic seed counts produce wide uncertainty; a conservative assessment may miss concept shifts; evaluation source copies and hashes are not cryptographic attestations; and synthetic calibration results may not transfer to real fraud data. Treat these as open until supported by separate evidence.

Phase 4.6 risks include unrecognized concept drift, changing prevalence and label selection confounding conditional score strata, 0.08 effect threshold being larger than observed development stratum differences, overlapping-window multiple looks, limited class counts, calibration-dependent loss behavior, and broad uncertainty from 10 concept seeds. The nominal Fisher adjustment does not provide sequential family-wise error control.

Phase 5 residual risks: failed concept detection; local authorization metadata is not authenticated access control; available-label selection can be biased despite the equal-age overall-partition coverage gate; recent subwindows and subgroups have no separate coverage gate; one-shot deferred runs are not resumable; candidate selection compares several models on one cohort; measured time and assumed financial weights are not production cost guarantees; candidate artifacts require trusted deserialization. A recurring synthetic regime showed a candidate improving comparison AP while later underperforming the champion.

Phase 6 development risks: caller-supplied timestamps are not authenticated; fingerprint components can conflate environments with different conditional relationships; shared historical scores can mislead; the bootstrap is not proven under arbitrary dependence or repeated selection; local joblib artifacts require trust beyond a checksum; model reuse and independent synthetic benchmarks and ablations are complete; real-fraud validation, authenticated operation and production protection remain unverified.

Phase 6 reproducibility risk: measured training time contributes to ranking, so timing variability can affect close decisions even though the representative replay matched. The five-seed wall-time interval is conditional on one machine and fixed policy order; it is not evidence of production savings.
# Phase 7 registry risks

Local operator assertions and validation provenance are unauthenticated; checksums do not authenticate artifacts; serialized models can execute code; filesystem races and machine failure remain outside the verified safety boundary. Weak count defaults are mechanical research minima, not evidence of production suitability. The detector reliability failure and Phase 6 mixed/inconclusive findings remain unchanged.

# Phase 8 explanation risks

Feature attributions depend on their background and are not causal. The forest replacement method is order-dependent and may produce implausible combinations. Local model availability and evidence timestamps are unauthenticated assertions. Statistical or explanation changes do not establish concept drift; the Phase 4.6 detector failure remains unresolved. Explanation values and free-text evidence may reveal sensitive information, so use local access controls and disclose raw values only deliberately.

# Phase 9 application risks

The local single-process job ledger has no multi-worker coordination or preemptive isolation; operator assertions are unauthenticated; historical manifests are only partially schema-validated; and incomplete dashboard views may not expose all evidence. Phase 4.6 detector reliability failed, Phase 6 research effectiveness remains mixed or inconclusive, and synthetic results do not establish real fraud performance. The research reference checksum is a detection measure rather than operating-system immutability. See [application security boundary](APPLICATION_SECURITY_BOUNDARY.md).

