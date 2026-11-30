# Adaptation cost model

Candidate reports distinguish measured wall-clock training, prediction/evaluation time, sample counts, incremental update counts and Python-traced peak memory from assumed false-positive and false-negative cost weights. Python tracing omits memory outside its accounting and wall time depends on machine load. The recommendation policy ranks validated candidates by primary metric improvement minus the configured penalty per thousand training rows, then strategy name for deterministic ties. This reproducible row-count proxy is not measured financial cost; zero penalty disables cost weighting. Financial error costs are explicit assumptions, not actual banking losses. Failed attempts record their elapsed time where measured.

The prototype budgets count model-training attempts and candidate evaluations, and reject candidates exceeding a configured elapsed training ceiling after completion; this is not a preemptive compute or memory quota. Calibration and evaluation times are measured separately when applicable.


The incremental baseline reports its initial fit time. The incremental candidate total training time includes both its initial fit and subsequent update; do not add the baseline time again. Wall-clock measurements are machine-dependent, and assumed false-positive and false-negative weights are not observed banking losses.
