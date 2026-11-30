# Phase 4.6 experiments

Synthetic data only. Frozen source/configuration hashes match: True; config SHA-256 `4c8d8ac6445aeb61d0d0bcfb0a55bd83b656e50806cded59bf7a88c52ba3f03a`. Final 801-820 were untouched during development. All paired strategies use the same model, transactions and label arrivals. Full data, snapshots and hashes are in `artifacts\outputs\phase46-final-a83f237b960140fda48d456b6dcccae8`; development outputs in `artifacts\outputs\phase46-development-7f6cfcb83fc9444ba61bf78b7737e86f`. Snapshots provide reproducible lineage, not signed or hermetic attestation.

## Development

On seeds 701-703, original/family/dual stationary incident totals were 3/0/0; strict sudden-covariate matches 3/3, 3/3, 3/3; sudden-concept matches 3/3, 0/3, 0/3. The predeclared selection rule selected dual. None of the development concept snapshots produced a conditional hit: their largest observed absolute stratum differences were 0.0413, 0.0501 and 0.0450, below the fixed 0.08 practical-effect gate. Development runtime median was 13.80 seconds per complete replay on this machine, including training, batch scoring and all observers; it is not per-detector overhead or online serving latency.

## Independent stationary controls

| Method | Incidents / 100,000 events | Per 1,000 | Runs with incident | 95% Wilson interval |
|---|---:|---:|---:|---|
| original | 28 | 0.280 | 14/20 | 48.1% to 85.5% |
| family | 0 | 0.000 | 0/20 | 0.0% to 16.1% |
| dual | 0 | 0.000 | 0/20 | 0.0% to 16.1% |

Zero observed incidents is not proof of zero risk. The Wilson upper bound on the fraction of stationary streams with an incident is 16.1%. Runtime dependence within a stream is not treated as independent Bernoulli events.

## Strict episode matching

First evidence and confirmation must both be after onset, with confirmation at most 1,000 events afterward and before any subsequent onset. Null delay means a missed episode; one event is one simulated minute. Other scenarios have small samples.

| Scenario | Runs | Original matched/episodes | Family matched/episodes | Dual matched/episodes | Dual delays |
|---|---:|---:|---:|---:|---|
| covariate | 10 | 7/10 | 10/10 | 10/10 | `[750, 750, 1000, 750, 750, 1000, 750, 750, 750, 750]` |
| concept | 10 | 6/10 | 0/10 | 0/10 | `[None, None, None, None, None, None, None, None, None, None]` |
| gradual | 3 | 1/3 | 0/3 | 0/3 | `[None, None, None]` |
| recurring | 3 | 2/9 | 0/9 | 0/9 | `[None, None, None, None, None, None, None, None, None]` |
| combined | 1 | 1/1 | 0/1 | 0/1 | `[None]` |
| weak | 1 | 1/1 | 0/1 | 0/1 | `[None]` |
| delayed | 1 | 0/1 | 0/1 | 0/1 | `[None]` |
| missing | 1 | 1/1 | 0/1 | 0/1 | `[None]` |
| quality | 1 | 1/1 | 1/1 | 1/1 | `[750]` |

The 95% Wilson interval for 10/10 is approximately 72.2%-100%; for 0/10 it is 0%-27.8%. Recurring episodes within the same stream are dependent, so episode-level Wilson intervals are not quoted for them. All recorded original, family and dual incidents, first evidence, confirmations, misses, overlap, duplicates, post-change label times and label-relative delays are retained per run. No new matching tolerance was introduced.

## Individual supervised channels

The Brier-loss ADWIN baseline receives arrived labels in arrival order. The conditional baseline uses mature reference-score strata and considers each positive snapshot separately; this individual-evidence comparison does not require incident persistence and its alarms are not directly comparable with aggregate incident counts. ADWIN counts are saved at snapshots, so exact alert times inside a snapshot interval are not available in these results. The table applies the matching window to the first snapshot showing a new alarm; this is an approximate exploratory count that can credit an alarm occurring before onset in an overlapping interval. It is not the strict acceptance metric.

| Scenario | ADWIN alarm count | ADWIN snapshot-window matches (approx.) | Conditional positive snapshots | Conditional strictly matched episodes |
|---|---:|---:|---:|---:|
| stationary | 0 | 0 | 0 | 0 |
| covariate | 10 | 10 | 0 | 0 |
| concept | 0 | 0 | 0 | 0 |
| gradual | 0 | 0 | 0 | 0 |
| recurring | 0 | 0 | 0 | 0 |
| combined | 1 | 1 | 0 | 0 |
| weak | 0 | 0 | 0 | 0 |
| delayed | 0 | 0 | 0 | 0 |
| missing | 0 | 0 | 0 | 0 |
| quality | 1 | 0 | 0 | 0 |

No stationary run received an adaptation-investigation recommendation (0/20) or suspected-concept tag (0/20). Absence of false diagnoses is not useful evidence of diagnostic sensitivity: the conditional channel produced no positive snapshots in the final concept scenarios. ADWIN also fired during covariate changes, illustrating that a loss alarm alone is not evidence of concept drift.

## Acceptance

- **PASS:** stationary dual rate 0/1,000, target <=0.08/1,000.
- **PASS:** sudden covariate 10/10, target >=80%.
- **FAIL:** sudden concept 0/10, target >=80%.
- **PASS:** false adaptation-investigation recommendations 0/20 stationary runs.
- **No leakage detected in implemented tests:** unarrived labels and simulator-only metadata do not control the tested runtime paths; tests are not a proof that every possible leakage path is absent.

Reliability acceptance and Phase 5 readiness remain unestablished. Continue covariate monitoring only as a bounded research observer; supervised concept monitoring remains experimental. A possible future fallback is operator-authorized offline candidate evaluation while keeping the champion frozen and prohibiting autonomous promotion. This is a proposal, not implemented or authorized Phase 5.

## Cost, calibration and reproduction

Median end-to-end evaluation replay runtime across all 51 final streams was 12.00 seconds on this machine. This includes model fitting, batch scoring, multiple observers and Python replay; per-channel cost and serving latency were not isolated.
The chronological three-seed calibration replication and full metrics are in [calibration study](CALIBRATION_STUDY.md). A separate three-seed development comparison found no concept ADWIN alarms for weighted, calibrated or unweighted logistic predictions; covariate alarms were 3/3, 2/3 and 2/3 respectively. This is a small sensitivity comparison, not a power estimate. No dynamic calibration or default model change was made.

A separate repeat of development stationary seed 701 reproduced every saved deterministic field, excluding wall-clock runtime. Its and the development study?s before/after hashes matched. The first repeat was executed before the development study; both use the same selected source and development configuration.

```powershell
python scripts/phase46_calibration_signals.py
python scripts/phase46_snapshot.py --stage development
python scripts/phase46_snapshot.py --stage repeat
python scripts/phase46_snapshot.py --stage final
```

The forensic audit additionally requires the local Phase 4.5 historical results at the path referenced by the launcher. The snapshot includes local source/configuration; generated datasets, models, outputs and artifacts remain outside Git.
