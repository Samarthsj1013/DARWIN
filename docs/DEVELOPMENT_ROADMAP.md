# Development roadmap and acceptance gates

Each phase starts only when authorized and ends with recorded evidence, test commands and limitations. Proposed gates are engineering targets, not achieved results. Thresholds for statistical performance and production operations must be selected before final evaluation.

| Phase | Scope | Measurable acceptance criteria |
|---|---|---|
| 0 | Architecture and research planning | Nine requested documents exist; environment versions and limitations recorded; dataset sources and related work linked; no application code, dependency installation or experiments. |
| 1 | Engineering foundation | Local Python environment, pinned dependencies, validated configuration, logging, reproducibility utilities, safe paths, diagnostics, tests and CI are established and verified. No model training. |
| 2 | Dataset engineering and static baseline | Seeded stationary data, optional ULB adapter, validation, chronological label-aware splits, three baseline pipelines, reports and tests. Streaming replay and monitoring remain future work. |
| 2.5 | Synthetic audit and baseline stability | Audit weak signal and evidence, run fixed multi-seed controls, implement validation evidence guardrails and document limitations. Phase 3 awaits approval. |
| 3 | Replay, monitoring and controlled drift simulation | Deterministic replay, delayed labels, frozen validation-selected models, separate truth, monitored cohorts and controlled experiments; no automated detector or adaptation. |
| 4 | Drift detection, evidence and diagnosis | Evaluate individual methods, incident aggregation and stationary false alarms on isolated synthetic scenarios; no automated adaptation. |
| 5 | Authorized offline adaptation research | Frozen champion, explicit authorization, chronological candidates and independent comparison; preserve failed detector results and no automatic promotion. |
| 6 | Historical adaptation memory research | Persistent as-of experiences, fingerprinting, guarded reuse, matched policy comparisons, adverse scenarios and ablations; report effectiveness without assuming improvement. |
| 7 | Future service and operational work (not authorized) | Scope and acceptance criteria require separate approval; any later API, UI, security and operations work must use verified research outcomes and preserve promotion safeguards. |

At every phase implement meaningful unit/integration tests and update status. Do not claim generalization or production readiness from passing synthetic tests. Exact acceptance thresholds for sample sizes, latency, resources and policy utility are unresolved and must be chosen from data and intended deployment context.

At the Phase 4.5 checkpoint, controlled candidate training, time-separated validation, cost accounting, audit and recoverability were proposed future work; an investigation-eligibility recommendation alone did not approve retraining.

Phase 4.6 reliability acceptance failed: the experimental dual observer missed 10/10 sudden concept episodes. The subsequently authorized fallback is operator-controlled offline candidate evaluation with a frozen champion; autonomous promotion remains unauthorized.

Phase 5 offline research was explicitly authorized and implemented; no autonomous trigger or promotion is authorized. Its independent synthetic findings and remaining limitations are recorded in [maturity-gated results](PHASE_5_MATURITY_EXPERIMENTS.md), with [earlier results](PHASE_5_EXPERIMENTS.md) preserved. Phase 6 historical-memory research was subsequently authorized and completed as a synthetic offline prototype, with mixed or inconclusive effectiveness; pre-decision context was isolated from later outcomes and compared with memory-free policies.

Phase 6 offline research is complete as classification B; evidence and limitations are recorded in [implementation status](IMPLEMENTATION_STATUS.md) and [the final report](PHASE_6_FINAL_REPORT.md). No Phase 7 work is authorized by this phase.
# Phase 7 checkpoint

An isolated model registry, explicit simulation approval and rollback are under implementation and verification; see [status](IMPLEMENTATION_STATUS.md). No Phase 8 implementation is authorized by this checkpoint.

# Phase 8 checkpoint

Offline explainability and evidence records are implemented for the model families documented in [prediction explainability](PREDICTION_EXPLAINABILITY.md). Check [current status](IMPLEMENTATION_STATUS.md) for verification and unresolved requirements. Phase 9 remains unauthorized.

# Phase 9 implementation checkpoint

Phase 9 is in progress, not accepted. Remaining work includes complete workflow integration, detailed page interactions and charts, cancellation/resource controls, robust artifact validation, the full 18-workflow browser suite and final documentation. See [implementation status](IMPLEMENTATION_STATUS.md). Do not begin Phase 10 without separate authorization.

