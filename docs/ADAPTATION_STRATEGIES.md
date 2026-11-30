# Adaptation strategies

The engine always compares the frozen champion on the same eligible comparison transactions. Batch full-history or recent-window logistic/forest candidates fit new preprocessing using eligible training rows. Recent windows can be bounded by event count and time; small windows fail explicitly. The alternative-family candidate is identified separately from same-family refitting.

Incremental research uses scikit-learn SGDClassifier with log loss and preprocessing fitted on initial historical data, then applies an ordered, duplicate-checked update batch from newly eligible labels. Its initial SGD model is reported as a separate comparator; standard LogisticRegression and RandomForest do not implement partial_fit. The batch model, model family and incremental updates are not interchangeable explanations for a score difference.

Threshold-only candidates reuse the fitted champion and change only a threshold selected on earlier available labels, with F1, precision/recall constraint and assumed-cost objectives supported. Thresholds cannot change ROC-AUC or average precision for identical scores. Sigmoid recalibration fits an earlier calibration period and selects its threshold on a different later period. Isotonic calibration is not implemented. No model or calibration method is selected based on final retrospective outcomes.
