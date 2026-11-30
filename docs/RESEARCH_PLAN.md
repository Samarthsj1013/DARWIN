# Research plan

## Hypothesis and memory
Hypothesis: under recurring, distinguishable conditions, using past adaptation outcomes to rank candidate strategies can improve recovery or cost-adjusted detection performance relative to an otherwise identical memory-free policy. This is conditional and may fail under new regimes, biased labels, misleading similarity or insufficient episodes.

An episode records a versioned, privacy-minimized signature (feature/score change summaries, detector settings, label coverage, mature performance where available), context/time bounds, candidate strategy and hyperparameters, training/validation windows and model IDs, costs, decision, eventual outcomes and uncertainty. No future information enters a signature at query time. A simple initial implementation stores records and uses standardized distance with missingness masks, top-k neighbors, minimum support and confidence; a declared weighted utility combines recovery and resource cost, with units and weights fixed on development data. Return a conservative default when out-of-distribution, sparse or uncertain. Version the signature, similarity and utility definitions; limit retention and avoid raw transaction identifiers.

Selection bias matters: observed outcomes are only for actions actually chosen. In controlled replay run comparable candidate strategies from the same checkpoint and record their costs; these counterfactual branches are evaluation instruments, not production observations. In operational records retain propensity/selection policy and do not imply untried actions succeeded. Outcomes mature only after their labels arrive. Prevent memory contamination across policy runs and future windows.

## Evaluation and ablations
Compare A static, B scheduled retraining, C drift-triggered retraining and D memory-informed evolution using the same initial model, data visibility, alert thresholds, compute accounting and promotion gate. Include C with the same candidate set and a fixed memory-free selector, plus D without memory, shuffled/mismatched memory, and retrieval-only versus cost-aware scoring. Evaluate cold start, first occurrence vs recurrence, unseen regimes, misleading matches, label delays and scarce labels. Report cost and failure rates as well as benefits. All branches must obey the same chronology and budgets; policy tuning uses development windows only.

## Related work and unresolved novelty
- [Gama et al., A Survey on Concept Drift Adaptation](https://doi.org/10.1145/2523813): general detection and adaptation.
- [Su?rez-Cetrulo, Quintana and Cervantes, A survey on machine learning for recurring concept drifting data streams](https://doi.org/10.1016/j.eswa.2022.118934): recurring concepts, model reuse and meta-learning overlap directly.
- [Dal Pozzolo et al., Credit Card Fraud Detection and Concept-Drift Adaptation with Delayed Supervised Information](https://boracchi.faculty.polimi.it/docs/2015_04_Credit_Card_Fraud_Detection_DalPozzolo_Boracchi_Caelen_Alippi_Bontempi.pdf): delayed labels and alert-feedback interaction.
- [Concept Drift Adaptation by Exploiting Drift Type](https://doi.org/10.1145/3638777): drift characterization informing adaptation overlaps with strategy selection.
- [A Probabilistic Framework for Adapting to Changing and Recurring Concepts in Data Streams](https://arxiv.org/abs/2408.09324): relevance of past experience in recurring concepts; check final publication and detailed assumptions.

These are starting points, not an exhaustive systematic review. Verify full texts, publication details and direct baselines, search case-based reasoning, meta-learning, contextual bandits, continual learning and cost-aware model selection before making a contribution claim. Establish whether the specific combination and measurable benefit remain distinct.
