# Phase 3 controlled streaming experiments

These are illustrative seeded synthetic simulations, not observations from banking systems. The frozen champion was selected only on eligible validation average precision. Each run uses 6,000 initial training rows, 2,000 validation rows and 400 replay rows; onset is evaluation index 200, so pre/post cohorts each contain 200 transactions. The primary seed is 201; stationary and sudden-concept were repeated with seed 202. All seed 201 scenarios share the same pre-change generated features and initial training data, except the missing-label scenario uses a three-hour initial delay rather than one hour. Frequency shift stores the numerical frequency as float, so its training-input representation hash differs even though values match. These small cohorts have few frauds; apparent differences can be noise.

|Scenario|Seed|Frozen model|Pre n / fraud|Post n / fraud|Pre AP / AUC|Post AP / AUC|Pre / post mean amount|Pre / post mean probability|Received / pending / missing|
|---|---:|---|---:|---:|---:|---:|---:|---:|---:|
|combined_missing|201|logistic|200 / 14|200 / 12|0.157 / 0.712|0.062 / 0.421|50.57 / 81.24|0.395 / 0.444|181 / 116 / 103|
|gradual_concept|201|logistic|200 / 14|200 / 11|0.156 / 0.711|0.094 / 0.449|50.57 / 47.51|0.396 / 0.381|340 / 60 / 0|
|incremental|201|logistic|200 / 14|200 / 17|0.156 / 0.711|0.329 / 0.650|50.57 / 47.51|0.396 / 0.432|340 / 60 / 0|
|prior|201|logistic|200 / 14|200 / 23|0.156 / 0.711|0.318 / 0.636|50.57 / 47.51|0.396 / 0.381|340 / 60 / 0|
|recurring|201|logistic|200 / 14|200 / 13|0.156 / 0.711|0.157 / 0.529|50.57 / 47.51|0.396 / 0.381|340 / 60 / 0|
|stationary|201|logistic|200 / 14|200 / 16|0.156 / 0.711|0.290 / 0.627|50.57 / 47.51|0.396 / 0.381|340 / 60 / 0|
|stationary|202|logistic|200 / 7|200 / 11|0.204 / 0.905|0.199 / 0.747|53.79 / 49.52|0.423 / 0.432|340 / 60 / 0|
|sudden_concept|201|logistic|200 / 14|200 / 10|0.156 / 0.711|0.043 / 0.393|50.57 / 47.51|0.396 / 0.381|340 / 60 / 0|
|sudden_concept|202|logistic|200 / 7|200 / 5|0.204 / 0.905|0.033 / 0.545|53.79 / 49.52|0.423 / 0.432|340 / 60 / 0|
|sudden_covariate|201|logistic|200 / 14|200 / 19|0.156 / 0.711|0.353 / 0.672|50.57 / 95.66|0.396 / 0.472|340 / 60 / 0|

## Label maturity and calibration

Online estimates below use every label received by observation end; retrospective estimates include all 400 simulated outcomes. The cohorts differ, so these estimates are not paired like-for-like. Ten-bin ECE is a descriptive statistic; it is not bias-corrected and is unreliable with few positives.

|Scenario|Seed|Online n / positives|Online AP|Retrospective AP|Online Brier|Retrospective Brier|Online ECE|Retrospective ECE|Runtime seconds|Peak Python MiB|
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
|combined_missing|201|181 / 12|0.236|0.085|0.193|0.219|0.345|0.355|19.08|8.12|
|gradual_concept|201|340 / 21|0.122|0.105|0.188|0.189|0.333|0.326|19.28|8.00|
|incremental|201|340 / 25|0.250|0.211|0.192|0.199|0.339|0.337|19.47|8.07|
|prior|201|340 / 31|0.244|0.219|0.182|0.183|0.303|0.296|19.33|7.99|
|recurring|201|340 / 21|0.140|0.128|0.187|0.187|0.333|0.321|18.48|7.99|
|stationary|201|340 / 24|0.218|0.192|0.181|0.182|0.324|0.313|18.26|7.99|
|stationary|202|340 / 14|0.165|0.181|0.200|0.205|0.380|0.382|18.45|7.98|
|sudden_concept|201|340 / 20|0.095|0.083|0.191|0.191|0.336|0.328|19.95|8.01|
|sudden_concept|202|340 / 11|0.121|0.092|0.203|0.212|0.389|0.397|18.83|7.99|
|sudden_covariate|201|340 / 27|0.304|0.266|0.208|0.215|0.353|0.351|18.41|7.34|

The sudden-covariate run increased average amount without necessarily degrading predictive ranking. In the combined/missing run, only 181 labels were received by the end; 116 remained pending and 103 were deliberately unavailable. Its online/retrospective estimates differ substantially, illustrating maturity and cohort effects. Some reported post-onset concept scores decline, but these small synthetic samples do not establish detector performance or adaptive recovery.

Peak memory is Python allocation peak measured by tracemalloc, not process RSS; timing includes model training, replay and reporting, and depends on machine and instrumentation. Snapshot JSON includes reliability-bin counts and mean predicted/observed rates. Full per-run files and reproducibility metadata are in the ignored local suite directory `artifacts/outputs/phase3-suite-176b26c4fe0a4c01af912350017d2cc7`. Run `python scripts/phase3_suite.py` in the locked environment to regenerate new run directories.
