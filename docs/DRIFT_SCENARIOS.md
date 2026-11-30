# Controlled drift scenarios

Scenario JSON version 1 specifies train, validation and evaluation sizes; onset and duration in evaluation transaction counts; a change pattern, mechanism, intensity and affected feature; seeded label delay/missingness and monitoring windows. `configs/scenarios/` provides eight examples. Training and validation precede any change; oracle strengths and onset are kept in a separate ground-truth artifact and are not passed to the model or monitoring.

- **Stationary:** zero shift.
- **Sudden:** full intensity from onset. **Gradual:** linear ramp over duration. **Incremental:** four discrete steps, each duration records. **Recurring:** alternate on/off regimes at the specified interval.
- **Covariate:** modifies amount multiplicatively, frequency multiplicatively, or device familiarity; labels are resampled from the same evaluation-period conditional risk formula. Training uses the existing Phase 2.5 generator, whose batch-calibrated intercept can differ slightly from the training-only intercept used for evaluation. Thus strict equality across the training/evaluation boundary is not guaranteed.
- **Concept:** modifies the amount-to-historical-spend risk coefficient in the logit, changing P(Y|X). It may also alter prevalence; it is not guaranteed to isolate conditional drift from prior changes.
- **Prior:** adds 0.8 ? intensity to the fraud logit. This changes P(Y|X) and is therefore a combined conditional/prior change, not mathematically pure label shift. **Combined** applies the covariate, concept and intercept changes.

The evaluation intercept is calibrated using initial training features only. The original stationary generator calibrates a batch-wide intercept from all generated features; this is a known synthetic dependence. Pre-change label generation is stochastic. Severity and seeds were configured before running comparisons, not tuned to their reported test scores. These mechanisms are illustrative and not claims about bank transaction behavior. No detector or adaptation is implemented.
