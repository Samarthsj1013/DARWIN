# Calibration study

The independent synthetic comparison trains a class-weighted logistic model, an unweighted logistic model, a random forest and a constant training-prevalence predictor. A sigmoid calibrator is fitted to the weighted logistic model in a separate chronological calibration window. Training, calibration, threshold selection and evaluation each use only labels available by their own cutoff. Threshold selection precedes evaluation. The detector comparison keeps the original model and does not dynamically recalibrate it.

Reported quantities include ROC-AUC and average precision for ranking, Brier score, Brier skill relative to training prevalence, log loss, expected calibration error and reliability-bin data, plus threshold-selected precision and recall. The reliability bins and ECE depend on binning and should be interpreted with sample counts. A lower Brier score does not by itself establish operational superiority, and the synthetic results do not justify a production model choice. See the local stage `calibration.json` for all measured values.

Development seed 501 (4,940 observable evaluation labels) produced weighted-logistic AUC 0.722 and Brier 0.201; sigmoid-calibrated weighted logistic retained AUC 0.722 and had Brier 0.0438; unweighted logistic AUC 0.717 and Brier 0.0436; forest AUC 0.683 and Brier 0.0531; prevalence reference AUC 0.500 and Brier 0.0464. These are one synthetic run, not evidence of deployment suitability. The weighted model ranks but strongly overstates probabilities in this setting; sigmoid calibration changes probability scale while preserving ranking in this run. No revised detector model was selected.

Final independent seed 601 produced weighted logistic AUC 0.735 and Brier 0.195; sigmoid-calibrated weighted AUC 0.735 and Brier 0.041; unweighted logistic AUC 0.744 and Brier 0.041; forest AUC 0.672 and Brier 0.050; prevalence reference AUC 0.500 and Brier 0.042. See [results](PHASE_4_5_EXPERIMENTS.md) for average precision, log loss, ECE, threshold precision and recall. The results remain one synthetic evaluation.

## Phase 4.6 replication across development seeds

All models use separate chronological train, calibration, threshold-selection, and evaluation windows; only labels available by each cutoff are used. These three synthetic seeds remain development evidence. Ranking quality, calibration and threshold decisions measure different properties. The calibrated models were not fed into the detector benchmark, so the effect of calibration on loss-detector power remains untested.

| Seed | Model | AUC | AP | Brier | Skill | Log loss | ECE | Precision | Recall | Evaluation positive / negative |
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| 701 | weighted | 0.741 | 0.171 | 0.199 | -3.250 | 0.587 | 0.365 | 0.155 | 0.370 | 243 / 4697 |
| 701 | weighted_sigmoid | 0.741 | 0.171 | 0.044 | 0.052 | 0.177 | 0.011 | 0.156 | 0.370 | 243 / 4697 |
| 701 | unweighted | 0.739 | 0.181 | 0.044 | 0.060 | 0.176 | 0.008 | 0.250 | 0.280 | 243 / 4697 |
| 701 | forest | 0.715 | 0.120 | 0.055 | -0.165 | 0.257 | 0.064 | 0.113 | 0.444 | 243 / 4697 |
| 701 | prevalence | 0.500 | 0.049 | 0.047 | 0.000 | 0.197 | 0.006 | 0.049 | 1.000 | 243 / 4697 |
| 702 | weighted | 0.722 | 0.192 | 0.193 | -2.531 | 0.573 | 0.338 | 0.241 | 0.268 | 287 / 4653 |
| 702 | weighted_sigmoid | 0.722 | 0.192 | 0.052 | 0.057 | 0.201 | 0.008 | 0.237 | 0.272 | 287 / 4653 |
| 702 | unweighted | 0.711 | 0.191 | 0.051 | 0.060 | 0.204 | 0.007 | 0.275 | 0.202 | 287 / 4653 |
| 702 | forest | 0.681 | 0.148 | 0.059 | -0.087 | 0.312 | 0.047 | 0.178 | 0.272 | 287 / 4653 |
| 702 | prevalence | 0.500 | 0.058 | 0.055 | 0.000 | 0.222 | 0.006 | 0.058 | 1.000 | 287 / 4653 |
| 703 | weighted | 0.760 | 0.177 | 0.207 | -3.293 | 0.604 | 0.378 | 0.231 | 0.171 | 251 / 4689 |
| 703 | weighted_sigmoid | 0.760 | 0.177 | 0.046 | 0.055 | 0.180 | 0.006 | 0.227 | 0.199 | 251 / 4689 |
| 703 | unweighted | 0.759 | 0.184 | 0.045 | 0.063 | 0.179 | 0.008 | 0.189 | 0.327 | 251 / 4689 |
| 703 | forest | 0.721 | 0.150 | 0.053 | -0.096 | 0.220 | 0.056 | 0.138 | 0.394 | 251 / 4689 |
| 703 | prevalence | 0.500 | 0.051 | 0.048 | 0.000 | 0.201 | 0.001 | 0.051 | 1.000 | 251 / 4689 |

Complete reliability-bin data, selected thresholds and partition counts are in `artifacts\outputs\phase46-development-7f6cfcb83fc9444ba61bf78b7737e86f\calibration.json`. A constant prevalence model may obtain low ECE while having no ranking ability. No dynamic calibration or new default was selected.

## Development-only calibration and Brier ADWIN comparison

A separate paired experiment on seeds 701-703 trained a weighted and unweighted logistic model, fitting a sigmoid calibrator on a later calibration window. It replayed arrived labels through independent River ADWIN detectors using Brier loss. This experiment uses no classification threshold; the following threshold-selection period is reserved but not used by the loss detector. It does not change the frozen final evaluation.

Across three stationary streams none of the three model variants alarmed. Across three concept streams none alarmed. Across three covariate streams weighted logistic alarmed 3/3, while sigmoid-calibrated and unweighted logistic each alarmed 2/3 and later in those runs. Weighted stationary Brier ranged 0.198-0.202 versus 0.043-0.048 for calibrated and unweighted probabilities. A lower Brier score improved probability quality in these synthetic examples but did not improve concept detection; ADWIN sensitivity depends on the scale and distribution of its input, and the covariate alarms show limited specificity. Three seeds cannot support general performance claims. The experiment used predictions and labels available by replay time; complete alarm indices and before/after source hashes are in `artifacts/outputs/phase46-calibration-signal-8d59dd66f36946c79600276edcc013c1/results.json`.

Reproduce with `python scripts/phase46_calibration_signals.py`. This separate development study is not a rerun or tuning of the final observer.
