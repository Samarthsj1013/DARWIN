# Phase 4 stationary incident audit

All 8 stationary false incidents are reconstructed from the original saved outputs. The original suite has an acknowledged source-lineage limitation. The complete machine-readable evidence, including warnings, window boundaries, detector effects and adjusted p-values, is in `artifacts\outputs\phase45-audit-e5965b4ef4e34cb58d2ed508d30a838e\false_incidents.json`. Generated artifacts are not committed.

The original rule combines detector observations without requiring independent families or the same signal across confirmation snapshots. Repeated tests and correlated feature/prediction signals can therefore contribute to the same incident; sequential and effect thresholds remain possible causes, not proven causal explanations. Label counts below are arrival-based, not equally aged cohorts.

## Seed 401, incident-0001

First 2020-01-06T17:30:00+00:00; confirmed 2020-01-06T21:40:00+00:00; resolved 2020-01-07T06:00:00+00:00; final classification: suspected concept drift. Reference: fixed eligible validation; 500-event window, 250-minute snapshots, Holm alpha 0.01, two confirmations and two quiet snapshots.

- 2020-01-06T17:30:00+00:00: 191 arrived labels (5 positive, 186 negative); insufficient evidence; detections: js:amount (effect=0.1256920073064327, adjusted p=None), js:probability (effect=0.10657036231763363, adjusted p=None), ddm:error (effect=None, adjusted p=None); 32 warning records (details in audit JSON).
- 2020-01-06T21:40:00+00:00: 441 arrived labels (20 positive, 421 negative); suspected concept drift; detections: ddm:error (effect=None, adjusted p=None); 57 warning records (details in audit JSON).

## Seed 401, incident-0002

First 2020-01-08T19:30:00+00:00; confirmed 2020-01-08T23:40:00+00:00; resolved 2020-01-09T08:00:00+00:00; final classification: suspected concept drift. Reference: fixed eligible validation; 500-event window, 250-minute snapshots, Holm alpha 0.01, two confirmations and two quiet snapshots.

- 2020-01-08T19:30:00+00:00: 500 arrived labels (18 positive, 482 negative); suspected concept drift; detections: metric_delta:average_precision (effect=0.11162048939176543, adjusted p=None), metric_delta:roc_auc (effect=0.11391439329727437, adjusted p=None), metric_delta:recall (effect=0.2508090614886731, adjusted p=None); 123 warning records (details in audit JSON).
- 2020-01-08T23:40:00+00:00: 500 arrived labels (21 positive, 479 negative); suspected concept drift; detections: metric_delta:average_precision (effect=0.08714685519693152, adjusted p=None), metric_delta:roc_auc (effect=0.10625711618383427, adjusted p=None), metric_delta:recall (effect=0.1793804900601017, adjusted p=None); 90 warning records (details in audit JSON).

## Seed 402, incident-0001

First 2020-01-06T17:30:00+00:00; confirmed 2020-01-06T21:40:00+00:00; resolved 2020-01-07T18:30:00+00:00; final classification: suspected concept drift. Reference: fixed eligible validation; 500-event window, 250-minute snapshots, Holm alpha 0.01, two confirmations and two quiet snapshots.

- 2020-01-06T17:30:00+00:00: 191 arrived labels (4 positive, 187 negative); suspected covariate shift; detections: js:amount (effect=0.11664192321028637, adjusted p=None); 0 warning records (details in audit JSON).
- 2020-01-06T21:40:00+00:00: 441 arrived labels (16 positive, 425 negative); suspected concept drift; detections: js:probability (effect=0.1010671857520149, adjusted p=None), ddm:error (effect=None, adjusted p=None), ddm:error (effect=None, adjusted p=None); 85 warning records (details in audit JSON).

## Seed 402, incident-0002

First 2020-01-07T22:40:00+00:00; confirmed 2020-01-08T02:50:00+00:00; resolved 2020-01-08T11:10:00+00:00; final classification: suspected concept drift. Reference: fixed eligible validation; 500-event window, 250-minute snapshots, Holm alpha 0.01, two confirmations and two quiet snapshots.

- 2020-01-07T22:40:00+00:00: 500 arrived labels (25 positive, 475 negative); suspected concept drift; detections: metric_delta:recall (effect=0.15958762886597935, adjusted p=None); 0 warning records (details in audit JSON).
- 2020-01-08T02:50:00+00:00: 500 arrived labels (19 positive, 481 negative); suspected concept drift; detections: metric_delta:precision (effect=0.17124070897655802, adjusted p=None); 0 warning records (details in audit JSON).

## Seed 402, incident-0003

First 2020-01-09T12:10:00+00:00; confirmed 2020-01-09T16:20:00+00:00; resolved 2020-01-10T00:39:00+00:00; final classification: suspected concept drift. Reference: fixed eligible validation; 500-event window, 250-minute snapshots, Holm alpha 0.01, two confirmations and two quiet snapshots.

- 2020-01-09T12:10:00+00:00: 500 arrived labels (28 positive, 472 negative); suspected concept drift; detections: metric_delta:recall (effect=0.24815905743740793, adjusted p=None), metric_delta:precision (effect=0.19245283018867923, adjusted p=None); 0 warning records (details in audit JSON).
- 2020-01-09T16:20:00+00:00: 500 arrived labels (33 positive, 467 negative); suspected concept drift; detections: metric_delta:recall (effect=0.19837550765385814, adjusted p=None); 0 warning records (details in audit JSON).

## Seed 403, incident-0001

First 2020-01-08T07:00:00+00:00; confirmed 2020-01-08T11:10:00+00:00; resolved 2020-01-08T19:30:00+00:00; final classification: suspected concept drift. Reference: fixed eligible validation; 500-event window, 250-minute snapshots, Holm alpha 0.01, two confirmations and two quiet snapshots.

- 2020-01-08T07:00:00+00:00: 500 arrived labels (17 positive, 483 negative); suspected concept drift; detections: metric_delta:precision (effect=0.16682199440820134, adjusted p=None); 0 warning records (details in audit JSON).
- 2020-01-08T11:10:00+00:00: 500 arrived labels (15 positive, 485 negative); suspected concept drift; detections: page_hinkley:probability (effect=None, adjusted p=None), metric_delta:average_precision (effect=0.08879161918321857, adjusted p=None), metric_delta:recall (effect=0.1759450171821306, adjusted p=None), metric_delta:precision (effect=0.16500711237553345, adjusted p=None); 0 warning records (details in audit JSON).

## Seed 404, incident-0001

First 2020-01-06T17:30:00+00:00; confirmed 2020-01-06T21:40:00+00:00; resolved 2020-01-07T14:20:00+00:00; final classification: suspected concept drift. Reference: fixed eligible validation; 500-event window, 250-minute snapshots, Holm alpha 0.01, two confirmations and two quiet snapshots.

- 2020-01-06T17:30:00+00:00: 191 arrived labels (14 positive, 177 negative); suspected concept drift; detections: js:probability (effect=0.11117987812687356, adjusted p=None), ddm:error (effect=None, adjusted p=None); 122 warning records (details in audit JSON).
- 2020-01-06T21:40:00+00:00: 441 arrived labels (26 positive, 415 negative); suspected concept drift; detections: ddm:error (effect=None, adjusted p=None); 12 warning records (details in audit JSON).

## Seed 404, incident-0002

First 2020-01-08T02:50:00+00:00; confirmed 2020-01-08T07:00:00+00:00; resolved 2020-01-08T19:30:00+00:00; final classification: suspected concept drift. Reference: fixed eligible validation; 500-event window, 250-minute snapshots, Holm alpha 0.01, two confirmations and two quiet snapshots.

- 2020-01-08T02:50:00+00:00: 500 arrived labels (29 positive, 471 negative); suspected concept drift; detections: metric_delta:roc_auc (effect=0.1085793153405783, adjusted p=None); 0 warning records (details in audit JSON).
- 2020-01-08T07:00:00+00:00: 500 arrived labels (31 positive, 469 negative); suspected concept drift; detections: metric_delta:roc_auc (effect=0.14645600168006534, adjusted p=None), metric_delta:recall (effect=0.151840990550668, adjusted p=None); 28 warning records (details in audit JSON).

## Interpretation and unresolved causes

The incident histories show which detectors fired, not why a particular stationary sample crossed a threshold. Small positive counts in some windows limit performance and diagnosis precision; the counts and windows are listed above. KS, PSI, Wasserstein and JS can respond to the same underlying sample; probability and feature responses can also share a model/input cause. Snapshots overlap heavily and repeated looks accumulate opportunities for alarms. Sequential detectors also have their own sensitivity. These are plausible contributors rather than quantified causal attributions. The reference was fixed within each run, so rolling-reference instability is not an explanation for these incidents; finite reference-sample variability remains possible. Arrival-order labels and current-event windows have different effective ages; delayed or selective labels can change the observed cohort. The separate calibration experiment addresses the probability-quality question, but cannot by itself prove the cause of any alarm. The evidence supports reviewing aggregation and maturity; it does not establish that an individual detector implementation is defective. The scenario-name shadowing discovered in a preliminary Phase 4.5 development run was a separate reporting defect; that run was discarded and the development partition rerun.
