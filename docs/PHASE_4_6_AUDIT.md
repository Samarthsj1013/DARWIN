# Phase 4.6 forensic audit

The generator changes log odds by `-2 * log1p(amount / (historical_spend + 1)) + 1` at full intensity. This is explicitly a conditional label mechanism. Features and fixed model predictions are not altered by the concept branch, although finite samples vary. The same term can change marginal prevalence; it is not a prevalence-preserving isolated concept change. Label-delay policy is unchanged. The probability comparison below evaluates both conditional mechanisms on identical post-change features using generator knowledge, which is never provided to the runtime observer.

Machine-readable reconstruction: `artifacts\outputs\phase46-development-7f6cfcb83fc9444ba61bf78b7737e86f\audit.json`. Historical Phase 4.5 source hashes were verified for the held-out run; this reconstruction trains the seeded model again and is retrospective.

| Seed | Observed fraud rate before / after | Mean absolute conditional probability change | Retrospective AUC before / after | Maximum online AUC drop within 1,000 events |
|---:|---:|---:|---:|---:|
| 601 | 0.050 / 0.024 | 0.034 | 0.746 / 0.606 | 0.069 |
| 602 | 0.044 / 0.021 | 0.035 | 0.767 / 0.563 | 0.126 |
| 603 | 0.043 / 0.016 | 0.034 | 0.712 / 0.495 | 0.182 |
| 604 | 0.048 / 0.025 | 0.035 | 0.737 / 0.555 | 0.134 |
| 605 | 0.047 / 0.018 | 0.032 | 0.782 / 0.638 | 0.009 |

The aggregate result cannot be attributed to a single proven cause. The 1,000-event observation window includes only partly post-change mature labels; an extra three-hour maturity rule and the 1,000-event rolling cohort leave pre-change records in the comparison. The baseline requires an AUC drop of at least 0.15 twice before the three-snapshot family confirmation. Seed 603 crossed the AUC threshold once, then fell below the 20-positive minimum; it therefore did not achieve persistence. The other four never crossed 0.15 within the tolerance. A retrospective pre/post AUC fall is not an online-available statistic at onset. No code defect was established as the cause of these misses.

## Seed 601

Amount KS 0.027; prediction KS 0.028. Snapshot records below are the online-observable family decisions from onset through 1,000 events. Positive/negative counts are mature labels; AUC drop is against the fixed reference. The complete evidence families and timestamps are in the machine-readable file.

- 2020-01-08T07:00:00+00:00: 49 positive, 951 negative; cohort mature_enough; AUC drop 0.06520567000202648; persistent False; families none; family candidate False; continue monitoring.
- 2020-01-08T11:10:00+00:00: 47 positive, 953 negative; cohort mature_enough; AUC drop 0.044388452724998806; persistent False; families none; family candidate False; continue monitoring.
- 2020-01-08T15:20:00+00:00: 45 positive, 955 negative; cohort mature_enough; AUC drop 0.00496885167154304; persistent False; families none; family candidate False; continue monitoring.
- 2020-01-08T19:30:00+00:00: 31 positive, 969 negative; cohort mature_enough; AUC drop -0.016443884197655967; persistent False; families performance; family candidate False; continue monitoring.
- 2020-01-08T23:40:00+00:00: 25 positive, 975 negative; cohort mature_enough; AUC drop 0.06931552907790639; persistent False; families performance; family candidate False; continue monitoring.

## Seed 602

Amount KS 0.027; prediction KS 0.026. Snapshot records below are the online-observable family decisions from onset through 1,000 events. Positive/negative counts are mature labels; AUC drop is against the fixed reference. The complete evidence families and timestamps are in the machine-readable file.

- 2020-01-08T07:00:00+00:00: 39 positive, 961 negative; cohort mature_enough; AUC drop -0.061292303762571; persistent False; families none; family candidate False; continue monitoring.
- 2020-01-08T11:10:00+00:00: 37 positive, 963 negative; cohort mature_enough; AUC drop -0.06288972269201365; persistent False; families performance; family candidate False; continue monitoring.
- 2020-01-08T15:20:00+00:00: 31 positive, 969 negative; cohort mature_enough; AUC drop -0.004058684308225535; persistent False; families none; family candidate False; continue monitoring.
- 2020-01-08T19:30:00+00:00: 26 positive, 974 negative; cohort mature_enough; AUC drop 0.06615926076311851; persistent False; families none; family candidate False; continue monitoring.
- 2020-01-08T23:40:00+00:00: 20 positive, 980 negative; cohort mature_enough; AUC drop 0.12581216725820754; persistent False; families none; family candidate False; continue monitoring.

## Seed 603

Amount KS 0.026; prediction KS 0.020. Snapshot records below are the online-observable family decisions from onset through 1,000 events. Positive/negative counts are mature labels; AUC drop is against the fixed reference. The complete evidence families and timestamps are in the machine-readable file.

- 2020-01-08T07:00:00+00:00: 45 positive, 955 negative; cohort mature_enough; AUC drop 0.03492919570273001; persistent False; families performance; family candidate False; continue monitoring.
- 2020-01-08T11:10:00+00:00: 39 positive, 961 negative; cohort mature_enough; AUC drop 0.0861819074598249; persistent False; families performance; family candidate False; continue monitoring.
- 2020-01-08T15:20:00+00:00: 39 positive, 961 negative; cohort mature_enough; AUC drop 0.10232428052207299; persistent False; families none; family candidate False; continue monitoring.
- 2020-01-08T19:30:00+00:00: 23 positive, 977 negative; cohort mature_enough; AUC drop 0.1817118601097718; persistent False; families none; family candidate False; continue monitoring.
- 2020-01-08T23:40:00+00:00: 19 positive, 981 negative; cohort incomplete_or_insufficient; AUC drop unavailable; persistent False; families none; family candidate False; insufficient evidence.

## Seed 604

Amount KS 0.016; prediction KS 0.023. Snapshot records below are the online-observable family decisions from onset through 1,000 events. Positive/negative counts are mature labels; AUC drop is against the fixed reference. The complete evidence families and timestamps are in the machine-readable file.

- 2020-01-08T07:00:00+00:00: 52 positive, 948 negative; cohort mature_enough; AUC drop -0.005842318874350494; persistent False; families performance; family candidate False; continue monitoring.
- 2020-01-08T11:10:00+00:00: 51 positive, 949 negative; cohort mature_enough; AUC drop 0.011180439729564617; persistent False; families performance; family candidate False; continue monitoring.
- 2020-01-08T15:20:00+00:00: 42 positive, 958 negative; cohort mature_enough; AUC drop 0.04770979812416065; persistent False; families performance; family candidate False; continue monitoring.
- 2020-01-08T19:30:00+00:00: 34 positive, 966 negative; cohort mature_enough; AUC drop 0.07737855043946451; persistent False; families performance; family candidate False; continue monitoring.
- 2020-01-08T23:40:00+00:00: 28 positive, 972 negative; cohort mature_enough; AUC drop 0.13415179650654407; persistent False; families performance; family candidate False; continue monitoring.

## Seed 605

Amount KS 0.030; prediction KS 0.036. Snapshot records below are the online-observable family decisions from onset through 1,000 events. Positive/negative counts are mature labels; AUC drop is against the fixed reference. The complete evidence families and timestamps are in the machine-readable file.

- 2020-01-08T07:00:00+00:00: 41 positive, 959 negative; cohort mature_enough; AUC drop -0.06679855717309535; persistent False; families none; family candidate False; continue monitoring.
- 2020-01-08T11:10:00+00:00: 44 positive, 956 negative; cohort mature_enough; AUC drop -0.0805143751020927; persistent False; families none; family candidate False; continue monitoring.
- 2020-01-08T15:20:00+00:00: 40 positive, 960 negative; cohort mature_enough; AUC drop -0.04328875858123549; persistent False; families none; family candidate False; continue monitoring.
- 2020-01-08T19:30:00+00:00: 30 positive, 970 negative; cohort mature_enough; AUC drop 0.0016006314531286092; persistent False; families none; family candidate False; continue monitoring.
- 2020-01-08T23:40:00+00:00: 23 positive, 977 negative; cohort mature_enough; AUC drop 0.0089360302206275; persistent False; families performance; family candidate False; continue monitoring.
