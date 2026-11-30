# Phase 6 experiments

## Development and preserved invalid runs

Development seed 2101 compared Euclidean and Manhattan distances on stationary and recurring concept streams. In each method, the memory and budget policies evaluated eight candidates across four episodes; the reuse policy loaded two historical artifacts. No candidate passed the recommendation gate. The original development output `artifacts/outputs/phase6-development-8df95b05fd1e4ef8bbc25df4f1aa4757` has valid source hashes, but its memory-free timing and unrestricted-reference comparisons are invalid: the former performed unnecessary retrieval and the latter had an undersized budget.

The subsequent development-v2 run `artifacts/outputs/phase6-development-v2-18f597af07444303ab136732051a1c9d` has matching source hashes but is invalid for candidate assessment because Windows path-length limits prevented artifact writes. Both runs are preserved. Corrected development v3 `artifacts/outputs/p6-3b5523e1b436` used seed 2103 and completed 28 episodes without candidate execution failures or champion mutation; budget, memory and reuse each evaluated eight candidates, full evaluated 28, reuse loaded two historical models, and no candidate was recommended. The fresh-seed 2105 smoke study `artifacts/outputs/p6-60223b8b3132` exercised six completed episodes, later candidate outcomes and one historical load. Development outcomes are not independent evidence.

## Frozen independent study

The predeclared [protocol](PHASE_6_PROTOCOL.md) used untouched seeds 3101–3105 for recurring concept and covariate streams, plus eight one-seed supplemental scenarios. It ran in `artifacts/outputs/phase6-workspace-b6c102c31f5e48a7a256323c14f19f67`; output is `artifacts/outputs/p6-4409c5991c8b`. Its manifest records the exact JSON and CSV filenames, configuration and matching before/after hashes. It produced 18 complete stream checkpoints and 252 policy-episode records. All 252 champion checksums remained unchanged. A read-only audit of 64 accepted experience references found zero cases without experience creation, ingestion and a comparison outcome available strictly before the current request. The source/configuration fingerprint was `f70b3e4200a90274b9607fee4acb9f15eb4a426b4152126fc23316e2688e486c`. Triggers were explicitly authorized and oracle-assisted, not detector successes. All results are simulated, and the champion never changed operationally.

The following is mean strictly later AP of the selected research candidate, or the champion when retained. Counts are episodes, not independent seeds. Each core scenario has five independent streams; supplemental scenarios have one. A dash indicates no adequately labeled later cohort.

| Scenario | Episodes per policy | Budget-limited, memory-free | Memory without reuse | Memory with reuse | Recommendations per policy |
|---|---:|---:|---:|---:|---:|
| Recurring concept | 10 | 0.0371 | 0.0371 | 0.0371 | 0 / 0 / 0 |
| Recurring covariate | 10 | 0.2725 | 0.2725 | 0.2725 | 1 / 1 / 1 |
| Stationary | 2 | 0.1919 | 0.1919 | 0.1919 | 0 / 0 / 0 |
| A–B–C–A | 2 | 0.1864 | 0.1864 | 0.1864 | 1 / 1 / 1 |
| Similar recurrence | 2 | 0.0990 | 0.0990 | 0.0990 | 0 / 0 / 0 |
| Unseen change | 2 | 0.0251 | 0.0251 | 0.0251 | 0 / 0 / 0 |
| Gradual return | 2 | 0.1488 | 0.1488 | 0.1488 | 1 / 1 / 1 |
| Combined recurrence | 2 | 0.0393 | 0.0393 | 0.0393 | 0 / 0 / 0 |
| Delayed labels | 2 | — | — | — | 0 / 0 / 0 |
| Selective missing labels | 2 | 0.0240 | 0.0240 | 0.0240 | 0 / 0 / 0 |

The delayed and selectively missing scenarios returned insufficient evidence at both opportunities for each adaptive policy. The missing-label AP is based only on available labels and is subject to selection bias. Small rounding differences are hidden in the table. The stationary control represents only one stream and cannot establish an alarm rate.

## Core matched comparison

The 20 core episodes per policy are clustered within five independently generated seeds shared by the two scenarios. The two-candidate memory-free and memory-only policies evaluated 40 candidates each; reuse also evaluated 40, including 10 historical models. The unrestricted reference evaluated 134 candidates. Reuse avoided 94 candidate evaluations relative to unrestricted reference and none relative to the two-candidate memory-free policy. Candidate counts include the initial SGD reference where present. Across all 36 episodes, the unrestricted reference evaluated 215 candidates versus 64 for each budget-limited policy; the reuse policy loaded 16 historical artifacts.

| Policy | Mean later AP | ROC-AUC | Precision | Recall | F1 | Brier | Log loss | Mean wall seconds/episode |
|---|---:|---:|---:|---:|---:|---:|---:|
| Static champion | 0.15467 | 0.64165 | 0.08388 | 0.60697 | 0.14531 | 0.24504 | 0.71146 | 0.054 |
| Scheduled full retraining | 0.15480 | 0.64137 | 0.08527 | 0.60474 | 0.14715 | 0.24299 | 0.70658 | 4.518 |
| Unrestricted candidate reference | 0.15480 | 0.64137 | 0.08527 | 0.60474 | 0.14715 | 0.24299 | 0.70658 | 12.672 |
| Budget-limited memory-free | 0.15480 | 0.64137 | 0.08527 | 0.60474 | 0.14715 | 0.24299 | 0.70658 | 5.382 |
| Memory without reuse | 0.15480 | 0.64137 | 0.08527 | 0.60474 | 0.14715 | 0.24299 | 0.70658 | 5.500 |
| Memory with reuse | 0.15481 | 0.64126 | 0.08435 | 0.60474 | 0.14588 | 0.24378 | 0.70821 | 4.853 |
| Historical frequency | 0.15480 | 0.64137 | 0.08527 | 0.60474 | 0.14715 | 0.24299 | 0.70658 | 8.945 |

The prespecified paired core comparison averaged episodes within each seed across scenarios. Budget-minus-reuse time differences per seed were 0.7632, 0.7968, 0.3878, 0.4101 and 0.2868 seconds: mean **0.529 seconds**, or about **9.8%** of budget-baseline time. The fixed-seed 10,000-resample percentile interval is **0.352 to 0.708 seconds**. Mean later AP difference, reuse minus budget, was approximately **+0.000005**. Each policy made one core recommendation; neither was harmful on its later cohort. This is far too little evidence to establish a low harmful-recommendation rate. Five seed units, deterministic policy execution order, single-machine wall-time variability and the simulator restrict the timing interpretation. Initial champion training and common stream generation are excluded from episode times. Measured inference, training, retrieval, candidate evaluation and model loading are contained in episode wall time; they must not be added again as independent costs. Financial error weights in candidate reports are assumptions, not banking losses.

Across the 20 core episodes, measured candidate training totals were 5.96 seconds for budget and 4.24 seconds for reuse, excluding the separately reported initial SGD comparator to avoid double counting. Candidate evaluation totals were 1.94 and 1.92 seconds respectively. Reuse retrieval took 0.73 seconds total, including part of model loading; the ten reused candidates recorded 0.082 seconds of total loading, which overlaps these and episode timings. Evaluation-only reference shortfall against the best unrestricted comparison candidate averaged 0.01229 AP for budget and memory, and 0.01223 for reuse; the reference is an oracle diagnostic and includes candidates that may fail validation.

## Recommendation and negative outcomes

Across all 36 episodes per matched policy, budget, memory and reuse each made three recommendations, retained the champion in 33 and deferred four runs for insufficient evidence. The three recommendations with known later outcomes all improved later AP in this small synthetic set; 0/3 harmful recommendations is not a safety guarantee. Reuse recommended a historical model once: in recurring covariate seed 3102 its later AP improvement over the frozen champion was 0.002862. The memory and budget policy instead recommended a newly trained full logistic model in that episode, with later improvement 0.002762. Across all episodes, compatible experiences were retrieved in 16/36 memory and reuse decisions, and each fell back 24/36 times. The full policy's Phase 5 records contained 152 rejected, 31 initially passing, 32 SGD reference and nine insufficient candidates; after the independent bootstrap gate, 180 candidate evaluations were rejected and only three passed. Mean later AP change across its 183 retrospectively scored persisted candidates was **−0.0154**, demonstrating that evaluating more candidates does not ensure improvement.

An additional retrospective audit of the 16 actual historical-reuse comparisons found five cases in which a prior candidate's comparison AP improvement was positive but its current independent comparison improvement was negative. All five were rejected by the current validation gate. Prior positive comparison is not equivalent to prior validation success; these observations do not establish protection against every harmful reuse.

The independent synthetic negative-fixture run `artifacts/outputs/p6n-a7c128128e36` (seed 3301; matching hashes) produced fallback for empty, negative, conflicting, sparse, stale, future-only, incompatible and missing-evidence experiences. Hidden-regime and future-label mutation left the fingerprint unchanged. Corrupt and incompatible artifacts were rejected. Mature-label coverage was 0.0 in the delayed fixture and 0.5183 in the selective-label fixture. These deliberately supplied synthetic outcomes test behavior; they are not measured banking results. The [ablation report](MEMORY_ABLATION_STUDY.md) records all component comparisons.

## Reproducibility

A separate snapshot replayed recurring-concept seed 3101 for budget, memory and reuse. All six episode records matched deterministic dataset hashes, candidate model hashes, strategy rankings, recommendation strategies and later AP; UUIDs, paths and timing are intentionally different. Main and replay source/configuration hashes each matched before and after. Replay output: `artifacts/outputs/p6-75bade12073d`. The ablation-only source correction and its separate fingerprint are documented in the [protocol](PHASE_6_PROTOCOL.md). Run commands and checkpoint-resume instructions are in [adaptation memory](ADAPTATION_MEMORY.md). The Phase 4.6 detector reliability failure remains unresolved.


To recompute the policy and paired core summaries into a new, non-overwriting file:

```powershell
.\.venv\Scripts\python.exe scripts\phase6_analyze.py artifacts/outputs/p6-4409c5991c8b --output artifacts/outputs/my-new-phase6-analysis.json
```

The post-study analysis command is separate from the frozen benchmark source; it verifies the completed run's lineage flag, reads the recorded results and creates its output exclusively.
