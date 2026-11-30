# Phase 5 v1 controlled adaptation experiments

This is the preserved v1 historical report. The later independent equal-age coverage study is documented separately in [maturity-gated results](PHASE_5_MATURITY_EXPERIMENTS.md).

This is synthetic research using predefined, oracle-assisted authorized triggers, not autonomous drift-triggered adaptation or operational recovery. Final source/configuration fingerprints matched: True; configuration SHA-256 `96cf4412b1093e5d142fb14e091d11e47e440f25f75b5df65a0fcd9e879e7a1b`. Final seeds 1001-1003 were not used in development. Raw local outputs, candidate reports, artifacts, metadata and CSV: `artifacts\outputs\phase5-final-6033631c9a6e409b8d992b4c6e67c213`. Development results: `artifacts\outputs\phase5-development-2418eaaf93ea494a8236a68f6f690424`. The data and models are generated local artifacts and are not committed.

## Development

Development used 901-902 for each core scenario and 901 for supplemental cases. It preserved the champion, retained it in both stationary controls, and selected recent logistic in both concept runs. The deliberately insufficient and data-quality conditions returned explicit statuses. A representative repeated development seed reproduced dataset and champion hashes, candidate model hashes, scores and decisions; UUIDs, paths and measured timings differ. Earlier development runs are preserved and not used as final evidence.

## Frozen independent comparison and later retrospective outcomes

The independent comparison is used for recommendations; later retrospective data are evaluated only after the recommendation. AP is average precision. A retained champion has no selected candidate. Retrospective outcomes show candidate potential; the operational champion remains frozen.

| Scenario | Seed | Outcome / recommendation | Champion / candidate comparison AP | Champion / candidate later AP |
|---|---:|---|---:|---:|
| stationary | 1001 | completed: champion retained | 0.1246 / -- | 0.1596 / -- |
| stationary | 1002 | completed: champion retained | 0.1804 / -- | 0.1776 / -- |
| stationary | 1003 | completed: champion retained | 0.1679 / -- | 0.1979 / -- |
| covariate | 1001 | completed: recent_logistic | 0.2750 / 0.2863 | 0.2580 / 0.2649 |
| covariate | 1002 | completed: recent_logistic | 0.2479 / 0.2688 | 0.2591 / 0.2814 |
| covariate | 1003 | completed: full_logistic | 0.2522 / 0.2651 | 0.2843 / 0.2984 |
| concept | 1001 | completed: recent_logistic | 0.0231 / 0.0644 | 0.0313 / 0.0696 |
| concept | 1002 | completed: recent_logistic | 0.0297 / 0.0488 | 0.0323 / 0.0601 |
| concept | 1003 | completed: recent_logistic | 0.0361 / 0.0610 | 0.0272 / 0.0489 |
| gradual | 1001 | completed: recent_logistic | 0.0231 / 0.0487 | 0.0313 / 0.0593 |
| recurring | 1001 | completed: recent_logistic | 0.0231 / 0.0610 | 0.1422 / 0.0971 |
| combined | 1001 | completed: recent_logistic | 0.0340 / 0.0960 | 0.0386 / 0.0860 |
| delayed | 1001 | insufficient evidence: champion retained | -- / -- | -- / -- |
| missing | 1001 | completed: recent_logistic | 0.0260 / 0.0362 | 0.0312 / 0.0495 |
| insufficient | 1001 | insufficient evidence: champion retained | -- / -- | -- / -- |
| quality | 1001 | data quality remediation required: champion retained | -- / -- | -- / -- |

Across 16 runs: 13 completed, 2 insufficient, and 1 quality-stopped. Candidate statuses: `{'rejected': 54, 'reference baseline': 13, 'recommended for future review': 22, 'insufficient evidence': 2}`. All 16 champion hashes remained unchanged. Three stationary runs retained the champion; zero observed is not proof of a zero rate. Only three seeds per core condition and one per supplemental condition were run, so these results have broad uncertainty. No paired block-bootstrap interval was calculated; point estimates and candidate selection on a common comparison cohort can be optimistic.

The recurring case is a warning: a recent-logistic candidate had better comparison AP but worse later AP (0.0971 versus champion 0.1422). A comparison-window gain did not guarantee recovery when the regime recurred. The original champion remained operationally unchanged throughout.

## Candidate strategies and measured costs

Means below use the 13 completed runs; the alternative family was forest in these runs. Candidate recommendations in this table mean passing validation, not final selection. Wall time is machine- and load-dependent; durations include Python tracing overhead.

| Strategy | Evaluated / records | Passed validation | Mean comparison AP difference | Mean training seconds |
|---|---:|---:|---:|---:|
| full_logistic | 13/13 | 5 | 0.0045 | 0.261 |
| recent_logistic | 13/13 | 9 | 0.0187 | 0.133 |
| incremental_baseline | 13/13 | 0 | -0.0475 | 0.000 |
| incremental_sgd | 13/13 | 5 | -0.0244 | 0.284 |
| threshold | 12/13 | 0 | 0.0000 | 0.000 |
| sigmoid | 12/13 | 0 | -0.0008 | 0.000 |
| alternative_forest | 13/13 | 3 | -0.0146 | 2.422 |

Threshold-only uses the same ranking scores, so its AP difference is zero; the AP objective cannot select it solely for a threshold gain. Initial SGD is reported as a separate reference to distinguish the incremental model family from the update. Full metrics, Brier skill, log loss, ECE, precision, recall, F1, assumed error costs, model checksums, data boundaries and per-candidate inference/calibration/evaluation timings are in each local report. Estimated financial costs are arbitrary weights, not banking losses.

The fixed oracle-assisted authorization is 3,999 one-minute events after injected onset; the comparison cutoff is 7,999 events after onset. These are scheduled observation times, not estimated earliest times at which each evidence gate became sufficient. The delayed case lacked sufficient eligible evidence at its configured cutoff. The benchmark did not estimate a recovery-time distribution.

## Engineering acceptance assessment

- Authorization and no promotion: **passed tested paths**; observation-only and unauthorized detector requests cannot fit candidates, and no promotion API exists. Local operator strings are not authenticated identities.
- Champion immutability: **passed** in 16 benchmark runs and automated tests; checksum comparison detects tested mutations, but is not OS-level write protection.
- Future-label and final-outcome isolation: **no leakage detected in implemented mutation tests**. Chronological stage boundaries and availability cutoffs are explicit; this is not a proof of every possible leakage path.
- Independent comparison, cost/strategy and rejection/deferral reporting: **implemented and exercised** in synthetic tests and benchmark runs.
- Reproducible generation: **passed representative repeat** for hashes and scores. UUIDs and wall-clock timings are intentionally variable.
- **Not fully established:** minimum label count is enforced, but the v1 engine did not implement an equal-age maturity/coverage gate for adaptation cohorts; the later v2 engine does. Delayed/selective label bias remains. Candidate execution is a one-shot offline sequence; deferred runs must be rerun and do not resume. Chronological stage cutoffs are simulated, not an independently enforced live scheduler. Unit tests cover core paths but do not exhaust every CLI, invalid input or failure branch. No real dataset or authenticated multi-user deployment was tested. These statements describe the v1 checkpoint; see the v2 report for subsequent safeguards and remaining limitations.

## Reproduction

See [protocol](PHASE_5_PROTOCOL.md) and [CLI commands](ADAPTATION_ARCHITECTURE.md). The original v1 engine is preserved in its copied source workspace; current scripts use the updated engine and cannot reproduce v1 without that workspace. Use the maturity-v2 commands in the current architecture for new runs. Do not reuse final seeds for tuning.
