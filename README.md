# DARWIN

Phase 9 application development is in progress and is **not yet accepted**. Local setup, ports and prototype limitations are in [the demo guide](docs/DEMO_GUIDE.md); actual test and integration evidence is in [Phase 9 verification](docs/PHASE_9_VERIFICATION.md). The interface uses synthetic research data and isolated simulated transitions, not live banking traffic or production deployment.

Phase 7 work adds an isolated registry simulation; its current verification status and limitations are in [implementation status](docs/IMPLEMENTATION_STATUS.md), with local commands in [model registry](docs/MODEL_REGISTRY.md). Phase 6 remains research classification B and the Phase 4.6 detector reliability gate remains failed. No production deployment or autonomous promotion is enabled.

Phase 8 adds local explanation prototypes for fitted logistic, log-loss SGD and forest pipelines and structured decision evidence. See [explainability architecture](docs/EXPLAINABILITY_ARCHITECTURE.md), [experiments](docs/PHASE_8_EXPERIMENTS.md), and [current status](docs/IMPLEMENTATION_STATUS.md) for verification and limitations.

DARWIN is a research-oriented adaptive ML framework with streaming monitoring, drift detection, authorized offline adaptation, historical memory and a local registry simulation. The dashboard and production deployment remain planned. See [architecture](docs/ARCHITECTURE.md), [methodology](docs/EXPERIMENTAL_METHODOLOGY.md), [roadmap](docs/DEVELOPMENT_ROADMAP.md) and [status](docs/IMPLEMENTATION_STATUS.md).

## Windows PowerShell development setup
Requires Python 3.12.6 and access to the pinned packages. From the project root:

```powershell
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m pip install --no-deps --no-build-isolation -e .
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m darwin.core.diagnostics
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
```

The lock records the verified Windows Python 3.12 dependency versions, including build backend and transitive dependencies, but does not include hashes or guarantee cross-platform resolution. No activation or execution-policy change is needed. Example configuration is in `configs/example.json`; paths are explicitly rooted, output directories are constrained to `artifacts/outputs`, and seeded generators do not mutate global RNG state. The containment check is not a security boundary against concurrent filesystem changes.

## Synthetic baseline workflow

```powershell
.\.venv\Scripts\python.exe -m darwin.cli generate data/synthetic/example.csv --size 20000 --prevalence 0.05 --seed 101 --delay-hours 12 --signal moderate
.\.venv\Scripts\python.exe -m darwin.cli validate data/synthetic/example.csv
.\.venv\Scripts\python.exe -m darwin.cli run data/synthetic/example.csv --seed 101
.\.venv\Scripts\python.exe -m darwin.cli summary artifacts/outputs/<run-id>/report.json
.\.venv\Scripts\python.exe -m darwin.cli evaluate data/synthetic/example.csv artifacts/outputs/<run-id>/logistic.joblib --threshold 0.65 --trust-artifact
```

Replace `<run-id>` with the printed ID. `train` is an alias for the complete `run` workflow. Both train all three models and evaluate retrospectively. Use `--train-fraction`, `--validation-fraction`, `--threshold` or `--model-params` (JSON mapping model names to scikit-learn parameters) to configure a run. Generation refuses to overwrite an existing CSV. Reports and trained pipelines live in unique ignored directories. The evaluation command scores every supplied row retrospectively; it is not an online evaluation. Joblib artifacts can execute arbitrary code: only load files you trust, with the explicit flag.

See [dataset details](docs/DATASETS_AND_BASELINES.md). ULB data has not been downloaded or tested; current access and license require verification before use. Operational adaptation and model promotion require separate approval.


## Phase 2.5 audit

The [audit report](docs/PHASE_2_5_AUDIT.md) contains five-seed legacy, moderate and shuffled-label comparisons and size/delay sensitivity results. Reproduce the full (multi-run) study with ` .\.venv\Scripts\python.exe scripts/phase25_audit.py` from the project root. Its outputs are saved to a fresh ignored directory. `--signal legacy` reproduces the original generator; weak, moderate and strong are artificial stress settings, not real fraud regimes. The default is 20,000 rows, one transaction/minute, a 12-hour simulated delay, and moderate signal. Threshold selection requires at least 500 eligible validation labels including 30 positive and 100 negative labels; otherwise it reports insufficient evidence and uses threshold 0.5. This fallback is a research convenience, not an authorized deployment or promotion. Policy settings can be supplied via `--threshold-policy` JSON.

## Phase 3 streaming replay

Run one versioned controlled scenario or the representative suite from the project root:

```powershell
.\.venv\Scripts\python.exe -m darwin.phase3 configs/scenarios/stationary.json
.\.venv\Scripts\python.exe scripts/phase3_suite.py
```

Each run uses an accelerated virtual clock and saves outputs to a unique ignored directory. See [streaming architecture](docs/STREAMING_ARCHITECTURE.md), [drift scenarios](docs/DRIFT_SCENARIOS.md) and [actual experiments](docs/PHASE_3_EXPERIMENTS.md). Drift is simulated; there is no automated drift detector or adaptive retraining. Operational adaptation and model promotion require separate approval.

## Phase 4 drift monitoring

Run a configured 5,000-event development scenario, inspect incidents, and run the independent suite from the project root:

```powershell
.\.venv\Scripts\python.exe -m darwin.phase4 run configs/scenarios/research_covariate.json --detector-config configs/detectors/default.json
.\.venv\Scripts\python.exe -m darwin.phase4 incidents artifacts/outputs/<run-id>
.\.venv\Scripts\python.exe -m darwin.phase4 benchmark artifacts/outputs/<run-id>
.\.venv\Scripts\python.exe scripts/phase4_suite.py
.\.venv\Scripts\python.exe scripts/phase4_report.py artifacts/outputs/<suite-id>
```

Replace the angle-bracket placeholders with printed directory names. The suite writes to a new ignored directory. [Detection](docs/DRIFT_DETECTION.md), [diagnosis](docs/DRIFT_DIAGNOSIS.md) and [actual results](docs/PHASE_4_EXPERIMENTS.md) describe assumptions, false alarms and limitations. Current incident behavior is not validated for automated model changes. Operational adaptation and model promotion require separate approval.

Phase 4.5 adds an experimental, conservative reliability observer around the preserved Phase 4 monitor. See [detector reliability](docs/DETECTOR_RELIABILITY.md), [incident audit](docs/PHASE_4_5_AUDIT.md), [calibration study](docs/CALIBRATION_STUDY.md), and [adaptation readiness](docs/ADAPTATION_READINESS.md). These remain controlled synthetic research; no model adaptation or promotion is implemented. The frozen study protocol and exact selection rule are in [Phase 4.5 protocol](docs/PHASE_4_5_PROTOCOL.md).

Reproduce after installing the locked environment: `python scripts/phase45_audit.py`, `python scripts/phase45_snapshot.py --stage development`, and `python scripts/phase45_snapshot.py --stage final`. Each study prints a unique output directory; summarize it with `python scripts/phase45_report.py <output-directory>`. The snapshot copies source/configuration into an ignored local workspace and verifies hashes before and after execution. Do not change source or configuration while a study is running.

The held-out Phase 4.5 synthetic evaluation is complete: [results and acceptance gates](docs/PHASE_4_5_EXPERIMENTS.md). Sudden concept recall failed, so Detector reliability remains unestablished; later offline Phase 5 research was separately authorized.

Phase 4.6 adds an experimental label-arrival and conditional-relationship observer. Its frozen synthetic evaluation failed sudden concept recall (0/10); autonomous adaptation remains unauthorized. See [audit](docs/PHASE_4_6_AUDIT.md), [concept intelligence](docs/CONCEPT_DRIFT_INTELLIGENCE.md), [power study](docs/STATISTICAL_POWER_STUDY.md), [protocol](docs/PHASE_4_6_PROTOCOL.md), and [results](docs/PHASE_4_6_EXPERIMENTS.md).

Phase 5 implements operator-authorized offline champion-challenger research only. The detector reliability gate remains failed; no operational model is updated and no automatic promotion exists. See [adaptation architecture](docs/ADAPTATION_ARCHITECTURE.md), [strategies](docs/ADAPTATION_STRATEGIES.md), [comparison and gates](docs/CHAMPION_CHALLENGER.md), [cost model](docs/ADAPTATION_COST_MODEL.md), [frozen protocol](docs/PHASE_5_PROTOCOL.md), and [maturity-gated independent results](docs/PHASE_5_MATURITY_EXPERIMENTS.md), and [preserved earlier results](docs/PHASE_5_EXPERIMENTS.md). This remains a research prototype; the detector reliability gate and production readiness are not established.

Phase 6 offline memory research is complete as a research prototype, with mixed or inconclusive effectiveness. See the [40-point final report](docs/PHASE_6_FINAL_REPORT.md), [independent results](docs/PHASE_6_EXPERIMENTS.md), [ablations](docs/MEMORY_ABLATION_STUDY.md) and [memory architecture](docs/ADAPTATION_MEMORY.md). The Phase 4.6 concept detector reliability gate remains failed; autonomous triggering and promotion are not enabled.
