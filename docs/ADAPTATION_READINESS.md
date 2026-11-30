# Adaptation readiness contract

The research observer separates detector evidence, confirmed incidents, mature-cohort performance assessment and the recommendation. It can report insufficient evidence, continue monitoring, data quality remediation, or eligibility to investigate adaptation. An incident alone, feature drift alone, and incomplete label cohorts cannot authorize adaptation investigation. A confirmed incident plus persistent adequately supported AUC decline may make an investigation eligible; this does not train, replace, promote or roll back a model. Data quality takes precedence.

Tags can coexist and record evidence and alternatives; AUC decline alone is not a causal concept-drift diagnosis. The conservative implementation does not currently emit a suspected concept or combined-shift label, and Brier deterioration is not proof of a calibration-specific mechanism. This conservatism reduces false causal claims but does not establish useful concept classification. Future evaluation must include independent validation, costs, rollback and delayed labels before any automated model changes are considered.

Phase 4.6 adds supervised evidence but retains the conservative Phase 4.5 adaptation-investigation recommendation. A conditional incident alone does not authorize adaptation. A failed concept sensitivity gate means no autonomous research or production promotion is justified.

Phase 5 adds an explicitly invoked operator-authorized offline research engine; a detector incident alone does not authorize or start training. Its recommendations do not activate a model. Label count, arrival-cutoff, fixed-horizon maturity and overall-partition coverage safeguards are implemented; they cannot eliminate selective-label bias, and recent subwindows and subgroups have no separate coverage gate. See [Phase 5 architecture](ADAPTATION_ARCHITECTURE.md).
# Registry simulation qualification

Phase 7 adds a separate research simulation pointer. It does not establish detector readiness, authorize production deployment or allow a memory recommendation to activate an operational model. See [current status](IMPLEMENTATION_STATUS.md).

