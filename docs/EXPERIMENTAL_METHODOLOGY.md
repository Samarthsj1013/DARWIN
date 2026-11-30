# Experimental methodology



## Protocol

1. Record dataset source, license, version, hash, schema, event-time interpretation and known feature provenance. Sort by time with a fixed stable ID tie-break; define immutable chronological initial train, development and final test intervals before fitting. Select window sizes after inspecting only permitted development data. If a period has too few positives, report it and use a prespecified wider window or mark metrics undefined.

2. Fit preprocessing and any resampling only on eligible training data; apply frozen transforms to later windows. Tune models, detector parameters, memory settings and alert thresholds on development rolling origins. Never tune using final test, future labels or future feature statistics. Check joined features existed at transaction time; exclude uncertain features or report sensitivity. Anonymized upstream transforms can prevent a full leakage guarantee.

3. Replay transaction events in event-time order; predict before revealing each outcome. Simulate label arrival separately using a seeded, documented delay/missingness model, including immediate, fixed, variable and never-observed labels and selection-biased investigator feedback. Clearly label these assumptions as simulations. Training, detectors, validation and memory see only labels arrived by the current replay time. Record event and arrival times. Handle late/revised labels and censoring explicitly.

4. Compare A static, B fixed schedule, C detector-triggered retraining, D memory-informed selection with same starting point, inputs, tuning budget, candidate set where relevant, promotion rules and stream. Predefine scheduling, triggers, search limits and compute budget. Run isolated state per policy and paired seeds/scenarios. Adaptation validation uses a later disjoint window and matured labels; promotion occurs only after validation completes. Final test is never reused for policy selection. Freeze an evaluation horizon and allow a separate label-maturation period for retrospective reporting only; no decisions may use those later labels early.

5. Synthetic abrupt, gradual, recurring and no-change streams have documented generators, seeds, change onset, duration and recurrence; if injecting changes into real data distinguish original from manipulated records and retain provenance. Run real chronological replay separately without assuming a known drift onset.



## Metrics and definitions

- Precision, recall, F1 at a development-selected fixed threshold; report confusion counts, positive prevalence, label coverage and precision/recall at a fixed alert budget. PR-AUC means average precision (state implementation); ROC-AUC and AP are undefined when necessary classes are absent. Separate online observed-label estimates from retrospective matured-cohort estimates; missing-not-at-random labels remain biased.

- Detection delay = first matched alarm time minus known injected onset; match each alarm to at most one change within a prespecified horizon, report misses and negative/pre-onset alarms separately. False alarms = unmatched alarms per fixed time or transactions in known stable intervals. Unknown real change points do not support ground-truth delay or false alarm claims.

- Recovery time = elapsed time from injected onset until a prespecified metric reaches a development-set reference band for a prespecified number of consecutive eligible windows; report non-recovery as censored at horizon and state label delay. Compare equal maturity and sample size. Report recurrent vs first-episode outcomes.

- Cost = measured training/inference wall time, CPU time, peak memory, hardware and runs, plus retraining count and frequency; include candidate searches and failed attempts, not just the selected model. Define operational units and budgets before runs.



Report per-seed and per-scenario results, paired differences, uncertainty intervals using time-block resampling where appropriate, censoring and sample counts. Seeds alone do not produce independent real datasets. Pre-register primary metric, minimum effect and test plan before final evaluation; exploratory outcomes remain labeled as such. Record code revision, dependency lock, hardware, data hash, configuration, seeds, timing and artifacts. Stationary synthetic baseline results exist locally; no drift experiments have been performed.



## Further planned evaluations

Synthetic scenarios must include sudden, gradual, incremental and recurring drift, plus no-change controls. Define scenario parameters and seeds in versioned configurations. Compare matched compute budgets and include memory-enabled versus otherwise identical memory-free ablations, cost-aware versus cost-blind selection, negative adaptation and deliberately misleading retrieval. On synthetic episodes with known regime identity, report retrieval precision at k, coverage and false matches; on real data retrieval relevance requires a prespecified defensible proxy and cannot be treated as ground truth. Report adaptation effectiveness against the incumbent and memory-free selector, including harmful changes and uncertainty. These are plans, not results. Insufficient independent validation evidence must defer promotion.



## Dataset acquisition and synthetic design

The [ULB source](https://www.kaggle.com/datasets/mlg-ulb/creditcardfraud) requires confirming current access conditions and license before download or use. Expected schema, not yet inspected: Time, V1?V28, Amount and Class. Verify columns, hash and provenance after authorized acquisition. Time is relative and upstream PCA provenance may compromise strict temporal guarantees. Split chronologically before fitting; simulate delayed, missing and selective labels explicitly as described above. A future seeded generator will expose regime schedule, drift type, onset, duration, recurrence, class prevalence and label arrival rules and emit known ground truth separately from visible events. Stationary and controlled synthetic scenarios are implemented; see [scenario design](DRIFT_SCENARIOS.md).



## Phase 2 baseline protocol

The synthetic generator creates independent stationary feature rows and Bernoulli fraud labels from a calibrated logistic risk function. The prevalence is an expectation, not a guaranteed count. Delays are a fixed simulation, not observed investigation times. Splits keep equal timestamps together; labels are eligible only by each partition cutoff for training and threshold selection. Test labels are used retrospectively, including those arriving after the final transaction. All missing values are rejected by validation, although preprocessing has imputation for separately supplied prediction inputs. The default threshold is chosen by validation F1 on a fixed grid only when evidence gates pass; otherwise a 0.5 fallback and explicit insufficient-evidence status are recorded; the untouched test is not used for selection. Average precision is reported, not trapezoidal PR-AUC. Each model sees identical partitions; preprocessing is fitted separately on its eligible training rows.



## Phase 2.5 controls

Seeds 101?105 and the moderate score were fixed before evaluation. Legacy, moderate and globally shuffled label nulls use identical model budgets. The null permutation preserves the overall class count and is a retrospective diagnostic. A separate seed 110 examines sample-size and delay sensitivity and threshold objectives; it is not used for model selection. See [audit](PHASE_2_5_AUDIT.md) for all results. A fallback threshold never constitutes evidence for model promotion. Changing withheld labels must not affect fitted models or threshold choices.



Phase 3 selects a frozen model using eligible initial validation AP and reports online-arrived and retrospective metrics separately. Pre/post cohort comparisons can have few positives and are descriptive; no detector delay, false alarm or adaptation metric is claimed. See [Phase 3 results](PHASE_3_EXPERIMENTS.md).



Phase 4 matching uses a prespecified 1,000-transaction post-onset window capped before the next episode, with one match per episode. Stationary controls estimate empirical false alarms; unmatched alerts outside the window on drifting streams are not necessarily true false alarms. See [detection](DRIFT_DETECTION.md) and [Phase 4 experiments](PHASE_4_EXPERIMENTS.md).


Phase 4.5 separates historical audit, development seeds 501–502 and independent final seeds 601–620. Model and scoring are held fixed within paired strategy comparisons. The full frozen scenarios, strict episode matching, acceptance gates and selection rule are in [the protocol](PHASE_4_5_PROTOCOL.md). Each snapshot saves SHA-256 lineage and reproducible seed and configuration information. Generated artifacts stay local and ignored.

Phase 4.6 forensic seeds 601-605 are historical; development seeds 701-703 and final seeds 801-820 are distinct. The [protocol](PHASE_4_6_PROTOCOL.md) preserves strict original matching. The independent-window [power study](STATISTICAL_POWER_STUDY.md) is illustrative and does not establish sequential detector error rates.

Phase 5 uses explicit synthetic oracle-assisted research triggers rather than relying on the failed concept detector. Development seeds are 901-902 and held-out seeds 1001-1003. The frozen comparison and later retrospective windows, candidate controls, exclusions and limitations are in [Phase 5 protocol](PHASE_5_PROTOCOL.md) and [results](PHASE_5_EXPERIMENTS.md).


Phase 5 maturity-v2 uses development seeds 1101?1102 and independent final seeds 1201?1203, with a three-hour label horizon and 90% overall-partition coverage. The final seeds are historical and must not be used to tune future policies. The [independent results](PHASE_5_MATURITY_EXPERIMENTS.md) distinguish comparison-time selection from later retrospective evaluation and report post-selection bootstrap limitations.

Phase 6 development must freeze new independent seeds, memory rules, budgets and acceptance criteria before final evaluation. Existing Phase 5 final seeds are historical and cannot be used for tuning. No Phase 6 final protocol or results are established yet; see [protocol status](PHASE_6_PROTOCOL.md).
# Phase 7 engineering fixtures

Lifecycle simulations use fresh local directories and synthetic artifacts. They exercise state and integrity controls, not fraud outcomes or production reliability. Measured local timings and the distinction between fixture reuse and full memory integration are documented in [Phase 7 experiments](PHASE_7_EXPERIMENTS.md).

# Phase 8 explanation methodology

Preprocessing is fitted before explanation and is never refitted. Reference selection and model availability are explicitly time bounded; attribution scales are not mixed. Synthetic explanation-change scenarios are not detector validation and do not prove causality. See [Phase 8 experiments](PHASE_8_EXPERIMENTS.md) for actual results and assumptions.

# Phase 9 application demonstrations

Phase 9 demonstrations invoke existing synthetic engines with explicit authorization. Their online results and later retrospective analyses must be labeled separately, and no information arriving after the decision cutoff may enter a decision. Application demonstration results are not a substitute for independent Phase 10 evaluation. Preserve all earlier frozen protocols and negative findings.

