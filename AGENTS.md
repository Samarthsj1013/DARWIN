# DARWIN: permanent project instructions

DARWIN is a research-oriented adaptive ML framework for fraud streams: monitor predictions, detect and diagnose change, compare adaptation strategies, retain adaptation history, and safely govern model versions. Historical adaptation memory is a hypothesis, not an established novel contribution. Phases 5 and 6 operator-authorized offline research are approved; no autonomous adaptation or model promotion is authorized.

## Engineering constraints
- Build genuine, reproducible ML behavior; never fabricate data, metrics, experiments, citations, verification, or test results. Label simulated changes and label availability explicitly.
- Respect event time and label availability time. Split chronologically; fit preprocessing, sampling, tuning, thresholds, memory and models using only information available at the decision time. Keep final test windows untouched.
- Independent, later validation is mandatory for every automated promotion; insufficient evidence means no promotion. Log decision, evidence and model lineage. Preserve a known-good rollback target; test recovery.
- Prefer modular, typed boundaries, simple local components and justified dependencies. Avoid premature distributed infrastructure. No secrets, private datasets, trained models or generated artifacts in Git.
- Do not deploy, push to GitHub or run destructive commands without user approval. Respect dataset terms and privacy.
- Each implemented module needs meaningful automated tests, including failure and leakage paths where applicable. Run relevant checks, report exact outcomes and untested limitations. Never describe planned functionality as implemented.
- Update docs/IMPLEMENTATION_STATUS.md after material changes; distinguish planned, implemented, tested and independently verified. Document assumptions, configuration, seeds, provenance and reproducibility limits.

Start each future session by inspecting the workspace, these instructions and implementation status. If instructions conflict, follow the user's latest explicit instruction and higher-priority constraints.

Phase 4.5 is authorized as a corrective research milestone. Phase 5 later received explicit authorization for operator-controlled offline research only. Preserve the immutable-by-convention copied workspace and before/after fingerprint policy for reliability studies. Do not change code or experiment configurations during benchmark runs; do not tune on the held-out final seeds. Historical Phase 4 artifacts and invalid runs must remain clearly identified and must not be overwritten.

Phase 4.6 is authorized as a completed corrective research milestone; reliability acceptance failed and Phase 5 later received explicit authorization for operator-controlled offline research only. Preserve the frozen 801-820 evaluation partition as historical evidence and require new independent seeds for future tuning and validation.

Phase 5 research is authorized only with explicit operator-approved requests. Keep the champion frozen; do not implement autonomous retraining, promotion, production rollback, or deployment. Use chronological independent comparison, preserve final evaluation isolation and audit rejected requests.

Phase 5 maturity-gated evaluation seeds 1201?1203 are historical evidence, not future tuning data. Preserve both Phase 5 v1 and v2 outputs. Phase 6 offline research was separately authorized. The maturity gate is overall-partition coverage, not a guarantee against subgroup or selective-label bias.

Phase 6 offline research concluded as classification B (engineering complete; research effectiveness mixed or inconclusive). Preserve the main final seeds 3101?3105, negative-fixture seed 3301, ablation seeds 3401?3402, all snapshots and negative results as historical evidence; do not tune future policies on them. The detector reliability failure remains unresolved. Phase 7 requires separate explicit user authorization.

Phase 7 was separately authorized for an isolated local model-registry simulation. The operational champion must remain frozen; promotions and rollbacks require explicit local operator assertions and may affect only the simulation pointer. Local assertions and SQLite are not authenticated production access controls. Do not deploy, autonomously trigger adaptation or promotion, overwrite historical artifacts, commit or push. Check the current Phase 7 status before relying on its implementation.

Phase 8 was separately authorized for offline explainability research. Preserve Phase 4.6's detector failure, Phase 6 classification B and the unresolved operational champion identification. Do not modify historical baseline artifacts, treat attributions as causal, claim explanation-based concept detection is validated, enable autonomous actions, deploy, build the frontend or begin Phase 9 without separate authorization. A model's data cutoff is not its availability time; require an explicit availability assertion and document any simulated assumption. Read the current implementation status before relying on Phase 8 results.

Phase 9 was subsequently authorized. Its current implementation is incomplete; consult `docs/IMPLEMENTATION_STATUS.md` before claiming acceptance. The Phase 2 seed-42 logistic artifact is designated as a research reference only, with checksum recorded in the application documentation. The isolated simulation registry and its active pointer are not a production champion. Never allow simulation transitions to change the reference, never enable autonomous adaptation or promotion, and preserve the previously documented research failures and Phase 6 classification B. The local job service requires a single API process and does not provide authenticated identities, preemptive resource limits or safe multi-worker coordination. Do not deploy, commit, push, overwrite historical artifacts or begin Phase 10 without separate authorization.
