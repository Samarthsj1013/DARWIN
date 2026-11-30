# Phase 4 detector experiments

These are offline synthetic research results, not evidence of production-ready fraud monitoring. Detector settings were fixed before final seeds 401?405. Two development runs used seeds 301 and 302. The study covers 24 runs: five seeds each for stationary, sudden covariate and sudden concept; one seed for each other scenario. Each stream has 5,000 replay transactions at one per minute (83.33 hours), onset at index 2,500, snapshots every 250 minutes and a last-500-event detector window. The fixed reference is eligible validation data, without access to the hidden onset. Default delays are one hour; a delayed condition uses 12 hours, and a missing condition uses exponential three-hour mean delay and 35% missingness.

The model was chosen by eligible validation AP and frozen. Scoring is vectorized once with the frozen rowwise sklearn model and scores are released in virtual-time order; no test labels or hidden schedule are passed to detectors. This is suitable for the specified rowwise frozen model but does not measure online serving latency. Monitoring and detector runtime are measured on this machine.

Matching was fixed at one alert per episode from onset through 1,000 transactions later, truncated before the next onset. One transaction equals one simulated minute. Matching counts alarms outside tolerance as unmatched; in drifting streams such alarms may be late or repeated responses, so the field named `false_alarms` in machine JSON is not necessarily a causal false-alarm count. Stationary controls provide the interpretable empirical false-alarm estimate. A zero-delay confirmation can have accumulated evidence before onset; see below.

## Aggregate incident detection by scenario

|Scenario|Runs|Episodes|Matched|Missed|Unmatched alerts|Delays (transactions/minutes)|Received labels|
|---|---:|---:|---:|---:|---:|---|---|
|stationary|5|0|0|0|8|[]|[4940, 4940, 4940, 4940, 4940]|
|covariate|5|5|4|1|4|[500, None, 250, 0, 500]|[4940, 4940, 4940, 4940, 4940]|
|concept|5|5|4|1|6|[750, None, 250, 0, 1000]|[4940, 4940, 4940, 4940, 4940]|
|gradual|1|1|1|0|1|[750]|[4940]|
|incremental|1|1|1|0|1|[500]|[4940]|
|recurring|1|3|2|1|1|[750, 800, None]|[4940]|
|prior|1|1|1|0|1|[750]|[4940]|
|combined|1|1|1|0|1|[750]|[4940]|
|delayed|1|1|0|1|2|[None]|[4280]|
|missing|1|1|1|0|0|[1000]|[3097]|
|weak|1|1|1|0|1|[750]|[4940]|
|quality|1|1|1|0|1|[500]|[4940]|

The stationary aggregate produced **8 incidents in 25,000 events**, or 0.32 per 1,000 events (about 0.46 per simulated day). Single amount KS and probability ADWIN produced zero stationary alarms in these five streams. The aggregation is therefore not demonstrably superior; its current false-alarm behavior is a blocker to calling it reliable.

## Individual methods on the three five-seed core conditions

|Method|Stationary false alarms / 25k|Covariate episodes detected / 5|Concept episodes detected / 5|
|---|---:|---:|---:|
|ks_amount|0|5 / 5|0 / 5|
|psi_amount|0|5 / 5|0 / 5|
|wasserstein_amount|0|5 / 5|0 / 5|
|js_amount|2|5 / 5|0 / 5|
|ks_probability|0|5 / 5|0 / 5|
|adwin_probability|0|5 / 5|0 / 5|
|page_hinkley_probability|1|5 / 5|1 / 5|
|ddm_error|9|3 / 5|0 / 5|
|adwin_brier|0|5 / 5|0 / 5|
|aggregate|8|4 / 5|4 / 5|

Of 17 temporally matched aggregate incidents, 2 began accumulating evidence before the corresponding onset. Confirmation alone therefore does not establish a response to the change. The diagnosis at confirmation matched the coarse illustrative scenario label in 12/17 matches; these labels overlap and are not causal ground truth. Stationary incidents frequently received ?suspected concept drift,? demonstrating specificity problems. Recurring drift had three oracle episodes and one missed episode; the last had only 100 events of follow-up.

## Delayed and missing labels

The delayed scenario received 4,280 of 5,000 labels by observation end and its aggregate missed the single episode under the 1,000-event matching rule. The missing-label scenario received 3,097 labels and matched its episode at the 1,000-event boundary. The arrival-order cohorts are selected and may be biased; missing labels are never treated as negatives.

## Calibration and computational cost

On separate development seed 303, unweighted logistic Brier was 0.051, AUC 0.745 and AP 0.178; balanced class weighting gave Brier 0.208, AUC 0.744 and AP 0.171. This suggests weighting contributes to poor calibration in this single synthetic comparison; no calibration model was fitted.
Mean total run time was 13.41 seconds and mean detector callback time was 2.55 seconds per 5,000 events. These values are machine-specific and include Python overhead. The profiled development run took 65.23 seconds with Python allocation peak 26.08 MiB; tracemalloc excludes native/process memory.

Full per-seed method metrics, precision, recall, F1, delays, misses, unmatched alerts, duplicate counts and diagnosis records are in `comparison.json` and `comparison.csv` under the ignored local suite directory `artifacts/outputs/phase4-suite-6a226642eb834b7c9cf699abc4a3b40c`. Reproduce with `python scripts/phase4_suite.py` followed by `python scripts/phase4_report.py <suite-directory>`; each report command creates a new uniquely named comparison subdirectory.

**Lineage limitation:** source files were edited while the suite process was running. The per-run source hashes in this historical suite were read from disk near each run?s end and do not necessarily identify the Python modules already loaded by that process. The suite loaded a fixed detector implementation at startup and its saved configuration and outputs are preserved, but those source hashes must not be treated as proof of the executed code. The runner now captures source hashes at run start; even those describe files, not a signed or hermetic build.

An inspection of the eight stationary incident histories found detection evidence from DDM error (6 recorded updates), ROC-AUC delta (5), recall delta (4), average-precision delta (2), precision delta (2), prediction JS (1) and probability Page-Hinkley (1). These are counts of evidence updates, not independent causes or unique incidents. They suggest that noisy labeled-performance thresholds and correlated signals merit investigation on new development data; they do not prove a causal mechanism. No settings were retuned on final seeds.

A post-suite reproducibility rerun of stationary seed 401 matched all original benchmark fields shared by both output versions and reproduced both incident diagnoses. A direct comparison of the complete JSON dictionaries returned false because the newer runner adds two timing-normalized benchmark fields; this does not establish bitwise reproducibility of timings or a signed code provenance. The new run is stored locally at `artifacts/outputs/phase4-8dc0fc03b93b4cd3a033fc55cf89ea29`.
