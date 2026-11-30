# Statistical power and detectability

Development-only Monte Carlo: 200 independent simulated reference/current window pairs per condition, with reference n=2,000. Two score strata have baseline fraud rates 3% and 7%; the changed condition raises the second stratum to 15%. The prevalence-scale condition halves these rates. For each pair, the same reference-stratified Fisher tests, two-comparison Bonferroni correction, minimum counts and 0.08 absolute effect gate as the prototype are used. Labels are sampled independently; effective current sample is `min(window, max(0, postchange duration - delay)) * (1 - missing fraction)`. This is an idealized single-window study, not replay-level power, not an estimator of sequential false-alarm rate, and not the Phase 4.5 generator. The duration is time since change, not a full 5,000/10,000/20,000 transaction replay.

| Window | Post-change events | Delay | Missing | Rate scale | Detection fraction: unchanged / changed | Eligible: unchanged / changed |
|---:|---:|---:|---:|---:|---:|---:|
| 500 | 1000 | 60 | 0% | 1 | 0.000 / 0.425 | 168/200 / 200/200 |
| 1000 | 1000 | 60 | 0% | 1 | 0.000 / 0.480 | 200/200 / 200/200 |
| 2000 | 1000 | 60 | 0% | 1 | 0.000 / 0.510 | 200/200 / 200/200 |
| 1000 | 2500 | 60 | 0% | 1 | 0.000 / 0.475 | 200/200 / 200/200 |
| 2000 | 5000 | 60 | 0% | 1 | 0.000 / 0.450 | 200/200 / 200/200 |
| 2000 | 10000 | 60 | 0% | 1 | 0.000 / 0.575 | 200/200 / 200/200 |
| 1000 | 2500 | 720 | 0% | 1 | 0.000 / 0.460 | 200/200 / 200/200 |
| 1000 | 2500 | 60 | 35% | 1 | 0.000 / 0.490 | 200/200 / 200/200 |
| 1000 | 2500 | 60 | 0% | 0.5 | 0.000 / 0.005 | 176/200 / 200/200 |

At 200 replicates, a proportion near 0.5 has an approximate 95% sampling margin of about 0.07. Zero observed false alarms does not establish a zero probability; an approximate one-sided 95% upper bound is 1.5%. Monte Carlo variation means small differences between rows are not evidence of a real effect. Lower prevalence also halves the injected absolute difference and falls below the fixed 0.08 effect gate, so its result does not isolate prevalence alone. Missingness is modeled as independent; outcome-dependent label selection is not evaluated.

The nominal 1,000-event tolerance is demanding: a fixed one-hour label delay leaves at most 940 post-change labels by its end, and an additional three-hour event-age requirement leaves at most 820 mature post-change events before allowing for snapshot spacing, confirmation, missingness and a rolling cohort containing pre-change events. These are upper bounds, not a proof that any specific scenario is statistically impossible. Strict original matching remains the acceptance protocol; no tolerance is extended. Larger windows can require longer before they consist mostly of post-change events. The study does not estimate a universal minimum detectable effect or sample size.

Raw development data: `artifacts\outputs\phase46-development-7f6cfcb83fc9444ba61bf78b7737e86f\power.json`.