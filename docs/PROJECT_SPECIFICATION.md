# Project specification

## Objective and scope
Evaluate whether adaptation informed by prior drift episodes improves fraud detection and recovery for a given computational budget, compared with simpler strategies. Start with offline reproducible replay; do not infer production effectiveness from replay. Later, provide an API and dashboard that display actual system events and evidence. The intended system supports binary fraud scores and configurable decision thresholds; an alert is not proof of fraud.

## Functional requirements
Ingest ordered transaction and label events; score with a versioned model; monitor feature/score distributions immediately and labeled performance only as labels arrive; detect and diagnose changes with uncertainty; propose and evaluate strategies; record outcomes and costs; independently validate promotion; register, audit and roll back versions; explain compatible predictions; compare policies under identical streams and budgets. Unavailable labels remain unknown, never negative by default. A feature shift is evidence of distribution change, not proof of concept drift or harm.

## Nonfunctional requirements
Reproducible replay with versioned configs, seeds, data hashes, code and environment; immutable decision lineage; deterministic tie-breaking; idempotent events; bounded retention; meaningful tests; traceable failures. Scalability targets require measurement rather than invented throughput. Access control, encryption, retention and threat modeling are prerequisites for real sensitive data, not claims of existing protection.

## Dataset candidates
1. [ULB credit card fraud](https://www.kaggle.com/datasets/mlg-ulb/creditcardfraud): real anonymized transactions; approximately 285k records, 492 frauds, two days in 2013. Time is relative; PCA-obscured features and short duration limit interpretation and claims about long-term recurrence. Dataset-wide PCA may itself have been fit using future records; provenance is unknown, so this is a documented benchmark limitation, not proof of fully leakage-free features. Verify current access, license, file hash and actual schema before use.
2. [IEEE-CIS](https://www.kaggle.com/competitions/ieee-fraud-detection/data): richer e-commerce transactions with relative TransactionDT and optional identity joins. Large, missing and anonymized fields; training labels only, unknown original availability times and feature construction. [Competition rules](https://www.kaggle.com/competitions/ieee-fraud-detection/rules) restrict use; verify access and terms. Audit every feature for availability at prediction time and joins for leakage.
3. Seeded synthetic streams with known change points, including recurring regimes, generated in later phases. They support detector ground truth and controlled counterfactuals but are not real fraud evidence. Do not present injected changes as observed real-world drift.

Use ULB for an accessible initial sanity check, synthetic streams for controlled drift, and IEEE-CIS as a later independent dataset if terms and resources permit. No dataset has been downloaded or inspected.
