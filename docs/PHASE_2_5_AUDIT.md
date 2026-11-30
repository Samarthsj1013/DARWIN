# Phase 2.5 stationary synthetic audit

This is a controlled synthetic engineering study, not a real fraud or drift evaluation. The original 5,000-row runs had only 16 and 15 eligible validation positives (seeds 42 and 43). Their saved reports confirm the previously reported AUC values. Weak original signal and small validation samples are supported contributors, not proof of a unique cause for either score.

The original development audit used 50,000 rows, seed 100, prevalence 4.84% and fixed 12-hour delay. Fraud/nonfraud mean amount was 65.99/49.12; historical spending 36.65/42.37; device familiarity 0.577/0.601. Pearson correlation with fraud was 0.0657 for amount and -0.0371 for historical spending. Univariate ROC-AUC: amount 0.5754; historical spending 0.4369 (0.5631 when reversed); frequency 0.4956. Numerical mutual information estimates ranged 0 to 0.00222 nats. Online/card fraud prevalence was 5.74%/3.94%; merchant and region associations were small. A 40-tree forest permutation importance on eligible validation gave AUC decreases of 0.0281 for amount, 0.0245 for channel and 0.0192 for historical spending; it is noisy and not causal. The full numerical correlation matrix and feature audit are in local JSON outputs.

## Prespecified evaluation

Seeds 101?105 were unused in the original runs and were fixed before comparison. Each setting used 20,000 rows, target prevalence 5%, one transaction per minute, fixed 12-hour delay, 60/20/20 chronological splits, and 50 forest trees. Legacy and moderate models share their corresponding feature draws; shuffled controls permute labels globally with a separate fixed seed and evaluate a retrospective null. The permutation fixes the total class count, so rows are not strictly independent under this control. Each validation window has 3,280 eligible labels and 720 unavailable labels. Validation positives range 156?178 for legacy and 158?167 for moderate.

|Generator|Model|Mean ROC-AUC ? SD|95% seed-mean t interval|Mean average precision ? SD|
|---|---|---:|---:|---:|
|legacy|dummy|0.500 ? 0.000|0.500?0.500|0.049 ? 0.004|
|legacy|logistic|0.608 ? 0.022|0.581?0.636|0.077 ? 0.006|
|legacy|forest|0.554 ? 0.023|0.525?0.583|0.061 ? 0.009|
|moderate|dummy|0.500 ? 0.000|0.500?0.500|0.049 ? 0.004|
|moderate|logistic|0.749 ? 0.021|0.723?0.775|0.184 ? 0.030|
|moderate|forest|0.703 ? 0.016|0.683?0.723|0.142 ? 0.017|
|shuffled|dummy|0.500 ? 0.000|0.500?0.500|0.048 ? 0.003|
|shuffled|logistic|0.499 ? 0.020|0.475?0.524|0.050 ? 0.005|
|shuffled|forest|0.507 ? 0.019|0.483?0.530|0.049 ? 0.005|

Intervals summarize only five independent generated seeds and assume seed-level independence; they do not represent real-world or dataset uncertainty. Mean test prevalence is approximately 0.049 for moderate, 0.049 for legacy and 0.048 for the shuffled control.

## Moderate-signal per-seed results

Confusion matrices are [[TN, FP], [FN, TP]]. Latency is batch-average microseconds per test row.

|Seed|Model|P|R|F1|AP|AUC|Balanced accuracy|Brier|FPR|FNR|Confusion matrix|Train s|Latency ?s|
|---:|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
|101|dummy|0.055|1.000|0.104|0.055|0.500|0.500|0.052|1.000|0.000|[[0, 3781], [0, 219]]|0.046|5.2|
|101|logistic|0.178|0.374|0.241|0.182|0.742|0.637|0.200|0.100|0.626|[[3402, 379], [137, 82]]|0.081|4.9|
|101|forest|0.190|0.297|0.232|0.143|0.710|0.612|0.055|0.073|0.703|[[3504, 277], [154, 65]]|1.037|18.2|
|102|dummy|0.048|1.000|0.092|0.048|0.500|0.500|0.046|1.000|0.000|[[0, 3807], [0, 193]]|0.060|4.5|
|102|logistic|0.173|0.311|0.223|0.153|0.716|0.618|0.200|0.075|0.689|[[3521, 286], [133, 60]]|0.060|4.1|
|102|forest|0.114|0.446|0.182|0.133|0.680|0.635|0.054|0.175|0.554|[[3140, 667], [107, 86]]|0.988|15.2|
|103|dummy|0.052|1.000|0.099|0.052|0.500|0.500|0.050|1.000|0.000|[[0, 3791], [0, 209]]|0.050|3.7|
|103|logistic|0.197|0.498|0.283|0.225|0.769|0.693|0.193|0.112|0.502|[[3368, 423], [105, 104]]|0.069|4.2|
|103|forest|0.164|0.349|0.224|0.156|0.704|0.626|0.054|0.098|0.651|[[3420, 371], [136, 73]]|1.220|14.9|
|104|dummy|0.045|1.000|0.087|0.045|0.500|0.500|0.043|1.000|0.000|[[0, 3819], [0, 181]]|0.057|4.4|
|104|logistic|0.160|0.337|0.217|0.160|0.754|0.627|0.200|0.084|0.663|[[3499, 320], [120, 61]]|0.079|4.2|
|104|forest|0.142|0.243|0.179|0.117|0.696|0.587|0.050|0.070|0.757|[[3553, 266], [137, 44]]|1.094|15.9|
|105|dummy|0.044|1.000|0.085|0.044|0.500|0.500|0.043|1.000|0.000|[[0, 3822], [0, 178]]|0.059|4.1|
|105|logistic|0.258|0.303|0.279|0.201|0.764|0.631|0.202|0.041|0.697|[[3667, 155], [124, 54]]|0.066|4.0|
|105|forest|0.150|0.416|0.221|0.159|0.724|0.653|0.048|0.109|0.584|[[3404, 418], [104, 74]]|1.076|15.4|

## Size, event interval and label delay sensitivity

Development seed 110, moderate generator and logistic model; results are exploratory. The 50k row case extends duration at one event/minute. The 20k 0.25-minute case holds event count fixed and increases event rate. Label counts for unavailable labels are retrospective only.

|Rows|Delay h|Interval min|Duration h|Train eligible / positive|Validation eligible / positive|Validation excluded / positive|Threshold status|Test AP|Test AUC|
|---:|---:|---:|---:|---:|---:|---:|---|---:|---:|
|5000|0|1|83.3|3000 / 126|1000 / 50|0 / 0|selected|0.113|0.644|
|5000|1|1|83.3|2940 / 124|940 / 47|60 / 3|selected|0.114|0.646|
|5000|6|1|83.3|2640 / 111|640 / 30|360 / 20|selected|0.115|0.649|
|5000|12|1|83.3|2280 / 104|280 / 15|720 / 35|insufficient_evidence|0.113|0.644|
|20000|12|1|333.3|11280 / 573|3280 / 180|720 / 38|selected|0.117|0.748|
|20000|24|1|333.3|10560 / 528|2560 / 145|1440 / 73|selected|0.115|0.747|
|50000|12|1|833.3|29280 / 1489|9280 / 483|720 / 37|selected|0.176|0.760|
|20000|12|0.25|83.3|9120 / 458|1120 / 59|2880 / 159|selected|0.115|0.746|

## Threshold objective comparison

Development seed 110; validation constraints 0.20, false-positive cost 1 and false-negative cost 10 are illustrative assumptions, not bank costs. Test figures are exploratory, not used to choose an objective.

|Objective|Threshold|Status|Test precision|Test recall|
|---|---:|---|---:|---:|
|f1|0.73|selected|0.162|0.250|
|recall_at_precision|0.70|selected|0.154|0.317|
|precision_at_recall|0.79|selected|0.178|0.171|
|cost|0.59|selected|0.114|0.537|

Recall-at-precision constraint was met on validation but not on the test sample; sample constraints are not guarantees. Class-weighted logistic probabilities are not necessarily calibrated; its Brier scores are high versus the dummy. The default evidence thresholds are pragmatic research guardrails, not statistical guarantees; threshold stability remains uncertain and was not bootstrapped.

Full machine-readable outputs are in the ignored local `artifacts/outputs/phase25-bb8f55b5a6054284a8ac72a59ab74ce6` directory, including per-run reports, counts and timing. Reproduce with `python scripts/phase25_audit.py` after installing the locked environment. The initial development audit was also run before modifying the generator.
