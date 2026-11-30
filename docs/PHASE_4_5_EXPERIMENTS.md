# Phase 4.5 independent synthetic evaluation

Frozen family strategy; source/configuration before and after hashes match: **True**. Protocol `phase45-v1`; canonical configuration SHA-256 `0090141a121f6d17bc20c05bb9e55cfc6d1a78af7f62d1aa537d337e90a059dc`. All results are synthetic, with one event per minute. Raw outputs and manifests: `artifacts\outputs\phase45-final-706867b7bdc3440b92214ffad46cdf18`. The copied workspace and source hashes are not cryptographic attestation. The initial development run with scenario-name shadowing is invalid and excluded.

## Stationary controls

Twenty independent 5,000-event streams; the same events and model drive all compared observers. Bootstrap resamples whole streams, not individual events. Zero empirical events cannot establish zero risk; the 95% Wilson upper bound on the run-level occurrence proportion is 16.1%.

| Method | False incidents | Per 1,000 | Per simulated day | Runs with incidents | 95% Wilson interval |
|---|---:|---:|---:|---:|---|
| original | 23 | 0.230 | 0.331 | 65% | 43.3%?81.9% |
| single | 0 | 0.000 | 0.000 | 0% | 0.0%?16.1% |
| family | 0 | 0.000 | 0.000 | 0% | 0.0%?16.1% |
| persistent | 0 | 0.000 | 0.000 | 0% | 0.0%?16.1% |
| ks_amount | 0 | 0.000 | 0.000 | 0% | 0.0%?16.1% |
| adwin_probability | 0 | 0.000 | 0.000 | 0% | 0.0%?16.1% |

Single-detector entries are individual alarms rather than aggregate incidents, so their counts are not identical operational units. Stationary run times to first false evidence (minutes; null means none):

- Original: `[1750, None, None, 1000, None, 250, 750, None, 750, 2000, 1250, 250, 250, None, None, 250, None, 2750, 4250, 250]`
- Family: `[None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None, None]`
- Original false suspected-concept runs: 12; revised: 0. The revised policy does not emit suspected-concept claims, so this reduction does not establish concept-diagnosis capability.
- Revised false adaptation-investigation runs: 0. This is a recommendation only; no retraining was performed.

## Strict sensitivity and detection delay

Matching requires first evidence and confirmation after onset, confirmation within 1,000 events and before the next episode. Each replay event is one minute apart; null means missed. Core covariate and concept use five seeds; every other scenario has one seed, so the exploratory results are not precise estimates.

| Scenario | Original matched / episodes | Revised matched / episodes | Revised delays, including misses | Revised pre-onset confirmed / overlapping / late / duplicates / unmatched |
|---|---:|---:|---|---|
| covariate | 3/5 | 5/5 | `[750, 750, 750, 750, 1000]` | 0 / 0 / 0 / 0 / 0 |
| concept | 2/5 | 0/5 | `[None, None, None, None, None]` | 0 / 0 / 1 / 0 / 0 |
| gradual | 1/1 | 0/1 | `[None]` | 0 / 0 / 1 / 0 / 0 |
| incremental | 0/1 | 1/1 | `[750]` | 0 / 0 / 0 / 0 / 0 |
| recurring | 1/3 | 0/3 | `[None, None, None]` | 0 / 0 / 0 / 0 / 0 |
| combined | 0/1 | 0/1 | `[None]` | 0 / 0 / 1 / 0 / 0 |
| weak | 0/1 | 0/1 | `[None]` | 0 / 0 / 0 / 0 / 0 |
| delayed | 0/1 | 0/1 | `[None]` | 0 / 0 / 0 / 0 / 0 |
| missing | 1/1 | 0/1 | `[None]` | 0 / 0 / 0 / 0 / 0 |
| quality | 0/1 | 1/1 | `[750]` | 0 / 0 / 0 / 0 / 0 |

Individual baselines (matched/episodes):
- covariate: amount KS 5/5; probability ADWIN 5/5.
- concept: amount KS 0/5; probability ADWIN 0/5.
- gradual: amount KS 0/1; probability ADWIN 0/1.
- incremental: amount KS 0/1; probability ADWIN 0/1.
- recurring: amount KS 0/3; probability ADWIN 0/3.
- combined: amount KS 1/1; probability ADWIN 1/1.
- weak: amount KS 1/1; probability ADWIN 0/1.
- delayed: amount KS 0/1; probability ADWIN 0/1.
- missing: amount KS 0/1; probability ADWIN 0/1.
- quality: amount KS 0/1; probability ADWIN 0/1.

Per-episode first eligible post-change label and label-relative delay are recorded in each run?s `metrics.*.strict.matches`. The first eligible observation is the injected onset event; snapshots are 250 minutes apart. Missing or late labels can yield insufficient evidence rather than a degradation conclusion. No oracle metadata enters the runtime observer.

## Acceptance gates

- **PASS** reduction: `{'value': 1.0, 'target': '>=0.75', 'passed': True}`
- **PASS** rate: `{'value': 0.0, 'target': '<=0.08/1000', 'passed': True}`
- **PASS** covariate_recall: `{'value': 1.0, 'target': '>=0.8', 'passed': True}`
- **FAIL** concept_recall: `{'value': 0.0, 'target': '>=0.8', 'passed': False}`
- **PASS** false_adaptation: `{'value': 0, 'target': '0 stationary runs', 'passed': True}`
- **PASS** false_concept: `{'baseline_runs': 12, 'revised_runs': 0, 'target': 'reduce', 'passed': True}`

The sudden concept target failed. Consequently Phase 4.5 reliability acceptance and Phase 5 readiness are not established, regardless of the other gates. Five-seed recall has wide uncertainty; Wilson intervals for 5/5 and 0/5 are approximately 56.6%?100% and 0%?43.4%, respectively. These gates are synthetic engineering targets, not production safety claims.

## Chronological calibration evaluation

A separate synthetic experiment uses train, calibration, threshold and evaluation periods, with only labels available at each cutoff. This is independent of the aggregation comparison. The prevalence reference is the training-period observed prevalence. Thresholds are selected on the preceding threshold window.

| Model | ROC-AUC | Average precision | Brier | Brier skill | Log loss | ECE | Precision | Recall |
|---|---:|---:|---:|---:|---:|---:|---:|---:|
| weighted | 0.7352 | 0.1437 | 0.1951 | -3.6001 | 0.5854 | 0.3621 | 0.1671 | 0.3059 |
| weighted_sigmoid | 0.7352 | 0.1437 | 0.0411 | 0.0304 | 0.1667 | 0.0065 | 0.1638 | 0.3059 |
| unweighted | 0.7445 | 0.1483 | 0.0408 | 0.0377 | 0.1650 | 0.0068 | 0.2143 | 0.2603 |
| forest | 0.6717 | 0.1135 | 0.0504 | -0.1883 | 0.2674 | 0.0601 | 0.1863 | 0.1735 |
| prevalence | 0.5000 | 0.0443 | 0.0424 | 0.0000 | 0.1819 | 0.0065 | 0.0443 | 1.0000 |

Calibration seed 601; observed partition sizes `[4940, 2940, 2940, 4940]`; training prevalence 0.0508. Reliability-bin counts and thresholds are saved in `calibration.json`. Ranking and probability quality are different properties; no default model was changed.

## Reproducibility and lineage

The repeated development stationary seed 501 reproduced dataset SHA-256, model SHA-256, all incident and decision data, and all other saved fields excluding elapsed time. Both completed development runs and the final run have matching pre/post source and configuration hashes. The first development run had correct lineage but invalid scenario labels and was discarded. Hashes are not signatures and execution is not a hermetic build.

Reproduction from an installed locked environment:

```powershell
python scripts/phase45_audit.py
python scripts/phase45_snapshot.py --stage development
python scripts/phase45_snapshot.py --stage development --repeat-seed 501
python scripts/phase45_snapshot.py --stage final
python scripts/phase45_report.py <printed-output-directory>
```

Do not tune using this final partition. Future iterations require new independent seeds and a new frozen protocol.

## Matching sensitivity analysis

Exploratory alternative: credit a confirmation within 1,000 events after onset and before the next onset even when its evidence began before onset; each incident is assigned at most once. This is a more permissive rule and is not the predeclared acceptance rule.

| Scenario | Original strict / permissive | Family strict / permissive |
|---|---:|---:|
| covariate | 3 / 3 | 5 / 5 |
| concept | 2 / 2 | 0 / 0 |
| gradual | 1 / 1 | 0 / 0 |
| incremental | 0 / 0 | 1 / 1 |
| recurring | 1 / 1 | 0 / 0 |
| combined | 0 / 0 | 0 / 0 |
| weak | 0 / 0 | 0 / 0 |
| delayed | 0 / 0 | 0 / 0 |
| missing | 1 / 1 | 0 / 0 |
| quality | 0 / 0 | 1 / 1 |

The 12-hour delayed-label scenario had zero timely reference labels and remained insufficient; the missing-label scenario also remained insufficient in the observed snapshots. The quality-anomaly scenario produced a data-quality remediation recommendation as well as earlier monitoring and insufficient-evidence states. These are one-seed observations.
