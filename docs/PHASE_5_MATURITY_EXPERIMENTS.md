# Phase 5 maturity-gated independent results

Frozen `phase5-maturity-v2` study with untouched final seeds 1201-1203; source/configuration before and after hashes matched: **True**. Configuration SHA-256 `291788ee7508055d531fb6c8d29eceb9ee59ccbd23822df031e3e44ecbbe5aaf`. Full local JSON, candidate artifacts, metadata, audit logs and CSV: `artifacts\outputs\phase5-maturity-final-0cac531314f34f82a00a78b0beaaacd2`. Development outputs: `artifacts\outputs\phase5-maturity-development-6c3e75a01cc44713b76acb0281d20a88`. The earlier v1 results are preserved separately in [the original report](PHASE_5_EXPERIMENTS.md). All streams are simulated and triggers are explicitly authorized, oracle-assisted research, not operational detector triggers.

## Independent results

Comparison AP determined the research recommendation; the strictly later retrospective AP did not. All operational champions remained frozen. One supplemental seed cannot establish general performance.

| Scenario | Seed | Outcome / recommendation | Comparison champion / candidate AP | Later champion / candidate AP |
|---|---:|---|---:|---:|
| stationary | 1201 | completed: champion retained | 0.1902 / -- | 0.1553 / -- |
| stationary | 1202 | completed: recent_logistic | 0.1694 / 0.1774 | 0.1562 / 0.1534 |
| stationary | 1203 | completed: champion retained | 0.1875 / -- | 0.1684 / -- |
| covariate | 1201 | completed: champion retained | 0.2705 / -- | 0.2409 / -- |
| covariate | 1202 | completed: recent_logistic | 0.2175 / 0.2417 | 0.2489 / 0.2716 |
| covariate | 1203 | completed: recent_logistic | 0.2804 / 0.2997 | 0.2397 / 0.2516 |
| concept | 1201 | completed: recent_logistic | 0.0316 / 0.0474 | 0.0235 / 0.0716 |
| concept | 1202 | completed: recent_logistic | 0.0225 / 0.1021 | 0.0289 / 0.0713 |
| concept | 1203 | completed: incremental_sgd | 0.0161 / 0.0230 | 0.0262 / 0.0479 |
| gradual | 1201 | completed: recent_logistic | 0.0316 / 0.0515 | 0.0235 / 0.0601 |
| recurring | 1201 | completed: recent_logistic | 0.0316 / 0.0457 | 0.1151 / 0.1025 |
| combined | 1201 | completed: recent_logistic | 0.0412 / 0.0818 | 0.0315 / 0.1070 |
| delayed | 1201 | insufficient evidence: champion retained | -- / -- | -- / -- |
| missing | 1201 | insufficient evidence: champion retained | -- / -- | -- / -- |
| insufficient | 1201 | insufficient evidence: champion retained | -- / -- | -- / -- |
| quality | 1201 | data quality remediation required: champion retained | -- / -- | -- / -- |

Run statuses: `{'completed': 12, 'insufficient evidence': 3, 'data quality remediation required': 1}`; candidate outcomes: `{'rejected': 51, 'reference baseline': 12, 'recommended for future review': 14, 'insufficient evidence': 7}`. Selection: `{'champion retained': 7, 'recent_logistic': 8, 'incremental_sgd': 1}`. All 16 champion checksums matched before and after. One of three stationary streams recommended a recent-window candidate; its later AP declined from 0.1562 to 0.1534. The recurring candidate also underperformed later: 0.1025 versus 0.1151. These are candidates' retrospective results, not operational model recovery.

The delayed and missing-label scenarios were explicitly deferred for insufficient mature-cohort coverage; the intentionally insufficient scenario and data-quality anomaly were also stopped. Fixed authorization occurred 3,999 events after onset and comparison ended 7,999 events after onset; these are scheduled times, not earliest evidence sufficiency or measured recovery times.

## Candidate strategies and costs

Mean differences below compare paired validation cohorts across completed runs and include negative results. Time is observed wall time, not an estimated financial loss; tracer and machine load affect it. Initial SGD time is now measured; total incremental time includes its initial fit, so do not add both as independent costs. The SGD initial model is a comparator, not a recommendation.

| Strategy | Evaluated / attempted | Passed gates | Mean AP change | Mean training seconds |
|---|---:|---:|---:|---:|
| full_logistic | 12/12 | 3 | 0.0031 | 0.238 |
| recent_logistic | 12/12 | 8 | 0.0154 | 0.123 |
| incremental_baseline | 12/12 | 0 | -0.0724 | 0.134 |
| incremental_sgd | 12/12 | 3 | -0.0211 | 0.265 |
| threshold | 9/12 | 0 | 0.0000 | 0.000 |
| sigmoid | 8/12 | 0 | -0.0005 | 0.000 |
| alternative_forest | 12/12 | 0 | -0.0093 | 2.239 |

Threshold-only uses identical ranking scores; its AP difference is zero. Actual FP/FN costs are unknown: reported financial costs use the request's explicitly assumed weights. Each candidate report includes classification, ranking and calibration metrics, label counts, boundaries, configuration, resource measurements and artifact hashes.

## Exploratory uncertainty

Paired 120-event block bootstrap within each selected comparison cohort; 1,000 resamples, performed after the frozen study and not used for selection. Intervals condition on the already-selected candidate and cohort, do not account for selecting among candidates, and do not establish real-world generalization.

| Scenario | Seed | Candidate | AP difference | 95% block interval |
|---|---:|---|---:|---|
| stationary | 1202 | recent_logistic | 0.0080 | -0.0166 to 0.0305 |
| covariate | 1202 | recent_logistic | 0.0242 | 0.0002 to 0.0449 |
| covariate | 1203 | recent_logistic | 0.0193 | 0.0118 to 0.0311 |
| concept | 1201 | recent_logistic | 0.0158 | -0.0137 to 0.0572 |
| concept | 1202 | recent_logistic | 0.0797 | 0.0171 to 0.1969 |
| concept | 1203 | incremental_sgd | 0.0069 | -0.0026 to 0.0188 |

Bootstrap output: `artifacts\outputs\phase5-uncertainty-dd344f39e7034b7aae28e3e476459e4a\results.json`. In particular the stationary 1202 interval spans zero; the retrospective performance was also slightly worse. Confidence intervals for selected strategies are exploratory and selection-biased.

## Maturity, safety and reproducibility

The frozen adaptation, calibration, threshold and comparison partitions use a three-hour observation horizon and at least 90% timely-label coverage, in addition to minimum total, fraud and legitimate counts. Events too young and labels not observed within the horizon are counted separately. The runtime does not infer whether an unobserved label is permanently missing. A fixed horizon and coverage threshold cannot eliminate selective-label bias. Coverage is checked at the overall partition level, not separately for each recent subwindow or demographic subgroup.

A representative development seed reproduced dataset and champion checksums, candidate model hashes, AP differences and candidate decisions after a timing-only instrumentation correction; UUIDs, artifact paths and runtime fields vary. The v2 development and final benchmarks ran in separate copied workspaces and verified source/configuration fingerprints. Checksums are not signed build attestations.

Automated tests cover denial of unauthorized requests, cutoff and future-label mutation, held-out-label isolation, same-cohort validation, champion hash checks, incremental duplicate IDs, threshold-only ranking preservation, strategy incompatibility, maturity coverage, late labels, and artifact checksums. No promotion API or autonomous detector-triggered execution exists. The operator field is a local research assertion, not authenticated identity. The benchmark uses simulated chronological stages, not a live scheduler; a deferred run is restarted. No real-fraud validation or production controls have been established.

## Reproduce

```powershell
python scripts/phase5_maturity_snapshot.py --stage development
python scripts/phase5_maturity_snapshot.py --stage repeat
python scripts/phase5_maturity_snapshot.py --stage final
python scripts/phase5_uncertainty.py <final-results-json>
```

The original v1 scripts reference the now-updated engine and cannot recreate the earlier v1 run without its preserved copied source workspace. The untouched 1201-1203 evaluation seeds are now historical and must not be reused to tune future policies.
