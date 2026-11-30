# Architecture

## Design and flow
A modular Python core runs a deterministic replay first; a thin FastAPI service and React/TypeScript client are later adapters over the same real domain services. Start in one process with local persistence; adopt PostgreSQL/MLflow when registry, concurrent access and audit requirements justify them. Redis/Celery, WebSockets, Docker and distributed workers are optional later operational choices, not prerequisites. Scikit-learn is the initial model baseline; River/ADWIN and other boosters, SHAP and Optuna require later compatibility and value checks. Phase 4 adds streaming distribution and sequential detectors, evidence aggregation and conservative incident diagnosis; adaptation remains planned.

`transaction -> schema/time validation -> prediction(model version) -> unlabeled monitoring -> drift evidence -> diagnosis -> candidate strategy -> training -> independent validation -> registry promotion -> monitoring/rollback`

A separate label event joins a prior prediction by stable ID at its **arrival time**; it updates eligible performance, error detectors and memory outcomes. The replay clock controls all access. Feature/score alarms can run without labels; label-dependent metrics and concept-drift diagnoses wait for mature evidence. Log missing, late, duplicate and revised labels explicitly.

## Module contracts
| Module | Input -> output / responsibility |
|---|---|
| Ingestion | Transaction and label events -> validated, ordered, idempotent events; source offsets and provenance. |
| Prediction | Features plus registry version -> score, threshold decision, timestamp and prediction ID. |
| Monitoring | Prediction and arrived label -> windowed metrics, counts, maturity and uncertainty; no fabricated scores for missing classes. |
| Detection | Timestamped eligible feature/score or error stream -> alarm with detector config, reference and evidence; control multiple tests. |
| Diagnosis | Alarm and available evidence -> hypotheses, affected features, confidence and unknowns; never equate a covariate shift with confirmed concept drift. |
| Evolution | Eligible past data and strategy -> candidate plus training lineage, resource usage and failure state; no direct promotion. |
| Memory | Past completed episodes -> filtered, ranked recommendations with evidence and fallback; never bypass validation. |
| Registry | Immutable model artifact references, preprocessing, schema, hash, metrics and lifecycle state; atomic active pointer. |
| Recovery | Health/evidence trigger -> audited restore of prior compatible approved version; guard against repeated flip-flops. |
| Explainability | Model, input and approved background -> supported explanation with version and limitations; redact sensitive values. |
| Benchmarking | Frozen stream/config/policy -> predictions, alarms, resources and analysis artifacts; isolate policy state. |
| Dashboard/API | Authenticated views/actions of actual events and state; surface latency, label coverage and unavailable values. |

## Safety and state
Events carry ID, event time, observed time, schema version and provenance. Models transition candidate -> independently validated -> approved -> active -> retired; rejected/failed states are retained. Training and tuning end before a disjoint, later validation interval; only labels available by decision time are used. Freeze validation data, metrics, thresholds and minimum class counts before evaluation; compare candidate to incumbent on the same eligible window. A test window remains untouched until final evaluation. Where labels are insufficient, reject/defer; never treat an unlabeled proxy as promotion proof. Future production gates require predefined non-inferiority and operational bounds, calibration, schema checks and an atomic compare-and-swap activation. Rollback restores artifact **and preprocessing/threshold/schema**; audit reason and previous pointer. Simulate promotion failures and recovery before any deployment.

## Proposed repository
```text
AGENTS.md  README.md  pyproject.toml
configs/                 # versioned experiment configuration
src/darwin/{ingestion,prediction,monitoring,drift,diagnosis,evolution,memory,registry,recovery,explainability,benchmarking}/
services/api/            # later FastAPI adapter
frontend/                # later React application
experiments/             # manifests and runnable protocols, no generated outputs
scripts/                 # reproducibility utilities
tests/{unit,integration,leakage,e2e}/
docs/                    # design and research documents
.github/workflows/       # later CI
```
The implemented modules include data.py, baseline.py, scenarios.py, streaming.py and phase3.py; the other domain directories shown remain plans. Keep local data, logs, artifacts, secrets and generated results outside tracked source; add ignore rules during implementation. An append-only audit log is an interface requirement, not a claim that a local file is tamper-proof.

See [streaming architecture](STREAMING_ARCHITECTURE.md) for implemented boundaries and limitations.

Phase 4 detector observers consume only virtual-time predictions and arrived labels. Ground-truth matching is a separate post-replay component; see [detection](DRIFT_DETECTION.md) and [diagnosis](DRIFT_DIAGNOSIS.md).

Phase 4.5 inserts a research-only reliability observer between monitoring and any future adaptation decision. It consumes predictions and labels only when they arrive, compares equal-age cohorts, groups related evidence, and records an incident assessment. The original monitor is retained for matched comparisons. Scenario truth is passed solely to post-replay evaluation. No adaptation engine or model registry operation is invoked. See [reliability](DETECTOR_RELIABILITY.md) and [assessment contract](ADAPTATION_READINESS.md).

Phase 4.6 adds a separate supervised arrival channel beside the preserved Phase 4.5 observer. It retains immutable prediction metadata, computes label-dependent losses, compares fixed reference-score strata and exposes qualified descriptive evidence. It does not update, retrain or replace models. See [concept drift intelligence](CONCEPT_DRIFT_INTELLIGENCE.md).

Phase 5 separates observation and detector recommendations from a separately invoked, operator-authorized offline research engine. Candidate generation, calibration, threshold selection and later comparison follow explicit cutoffs; the champion is checksum-checked and is never promoted or changed. Future promotion and historical memory remain unimplemented. See [adaptation architecture](ADAPTATION_ARCHITECTURE.md).

Phase 6 adds local append-only memory, observable fingerprints, explicitly authorized candidate ranking and checked historical artifact reuse; the frozen independent benchmark and ablations are complete with mixed or inconclusive research effectiveness. See [adaptation memory](ADAPTATION_MEMORY.md). Phase 4.6 concept-detection reliability remains failed.
# Phase 7 simulation note

The local [registry](MODEL_REGISTRY.md) stores immutable model metadata and an isolated simulated active pointer in SQLite. Explicit requests, local approval assertions and atomic transitions are separate from the operational champion and adaptation triggers. See the current [implementation status](IMPLEMENTATION_STATUS.md) before treating any Phase 7 requirement as verified.

# Phase 8 explainability note

The offline explainability layer reads trusted registry artifacts, fitted preprocessing, explicitly time-bounded reference cohorts and allowlisted decision evidence. It neither trains models nor changes simulation state. Prediction and evidence interfaces and current verification are described in [explainability architecture](EXPLAINABILITY_ARCHITECTURE.md) and [implementation status](IMPLEMENTATION_STATUS.md).

# Phase 9 application checkpoint

The in-progress local application architecture and its limitations are documented in [application architecture](APPLICATION_ARCHITECTURE.md). It is not an accepted production system; earlier phase descriptions remain historical.

