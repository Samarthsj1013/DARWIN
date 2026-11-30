# Historical adaptation memory

The Phase 5 outcome record separates request evidence from comparison outcomes, but early returns need not create a complete outcome record. It has no retrospective availability event or ingestion boundary. It must not be imported wholesale into an earlier memory state. The original Phase 5 policy remains available without memory.

Phase 6 keeps local research experiences and append-only outcome events in SQLite. Experience rows contain an identifier, stream, decision/creation/ingestion timestamps, fingerprint and candidate lineage metadata. Outcome rows contain separate identifiers, kind, availability/ingestion timestamps and observed comparison, failure or retrospective payloads. Primary keys prevent duplicates and SQLite triggers reject updates and deletes. Positive and negative candidates and explicit champion-retention/failed outcomes are retained. Strict timestamps are normalized to UTC nanoseconds. An as-of query requires experience creation and ingestion and each outcome's availability and ingestion to precede the decision. A later outcome does not rewrite an earlier record. Streams are isolated by default. SQLite triggers and supplied timestamps are not authenticated or tamper-proof production controls.

An explicitly authorized offline request captures observable evidence, retrieves compatible prior experiences, prioritizes permitted candidates, applies budgets and evaluates them against the frozen champion. The engine independently checks any trusted historical artifact and scores it on the current comparison cohort. A separate paired block-bootstrap gate can restrict the Phase 5 point-estimate result; no memory result activates a model. Later retrospective candidate outcomes are appended only after they become available. Deferred or failed work is recorded; the one-shot research job is restarted, not resumed at an internal stage. Experiment checkpoints support recovery between completed stream runs.

The controls and their limitations are detailed in [fingerprints](ENVIRONMENTAL_FINGERPRINTS.md), [retrieval](MEMORY_RETRIEVAL.md), [reuse](HISTORICAL_MODEL_REUSE.md), [policy](MEMORY_ASSISTED_POLICY.md) and [frozen protocol](PHASE_6_PROTOCOL.md). The independent study and ablations are complete; research effectiveness is mixed or inconclusive, as documented in [results](PHASE_6_EXPERIMENTS.md).

## PowerShell research commands

Create an authorized request using the existing `darwin.adaptation.cli request` workflow. A request must explicitly permit `historical_reuse` to use it. Replace all illustrative input paths, timestamps and schema-compatible scale JSON with actual local files; no private data, artifacts or credentials belong in Git.

```powershell
.\.venv\Scripts\python.exe -m darwin.memory.cli fingerprint .\data\transactions.csv --cutoff "2020-01-02T00:00:00Z" --family logistic --output .\artifacts\outputs\fingerprint.json
.\.venv\Scripts\python.exe -m darwin.memory.cli inspect .\artifacts\outputs\memory.sqlite --stream example --as-of "2020-02-01T00:00:00Z"
.\.venv\Scripts\python.exe -m darwin.memory.cli export .\artifacts\outputs\memory.sqlite --stream example --as-of "2020-02-01T00:00:00Z" --output .\artifacts\outputs\memory.csv
.\.venv\Scripts\python.exe -m darwin.memory.cli retrieve .\artifacts\outputs\memory.sqlite .\artifacts\outputs\fingerprint.json .\scales.json --stream example --as-of "2020-02-01T00:00:00Z"
.\.venv\Scripts\python.exe -m darwin.memory.cli rank .\artifacts\outputs\memory.sqlite .\artifacts\outputs\fingerprint.json .\scales.json .\request.json --stream example --budget 2
.\.venv\Scripts\python.exe -m darwin.memory.cli experiment .\request.json .\data\transactions.csv .\trusted-champion.joblib .\artifacts\outputs\memory.sqlite .\scales.json --stream example --family logistic --threshold 0.5 --observed-at "2020-02-01T00:00:00Z" --budget 2 --reuse --trust-artifact
.\.venv\Scripts\python.exe -m darwin.memory.cli benchmark --config configs/phase6/final.json
.\.venv\Scripts\python.exe scripts\phase6_snapshot.py --config configs/phase6/ablation.json
.\.venv\Scripts\python.exe scripts\phase6_snapshot.py --negative-seed 3301
```

Joblib can execute arbitrary code; the trust flag is appropriate only for a trusted local artifact. Output exports use exclusive creation. The benchmark launcher uses a new snapshot and output directory each time. For an interrupted run, from the printed snapshot directory use its original Python interpreter and `scripts/phase6_study.py --config configs/phase6/final.json --output <absolute-output-root> --resume <absolute-incomplete-run>`; source and configuration hashes must match. Preserve all earlier workspaces and invalid runs.

For a genuinely interrupted (not completed) main run, the concrete recovery pattern for this study is:

```powershell
Set-Location 'D:\Desktop\DARWIN\artifacts\outputs\phase6-workspace-b6c102c31f5e48a7a256323c14f19f67'
$env:PYTHONPATH = Join-Path (Get-Location) 'src'
& 'D:\Desktop\DARWIN\.venv\Scripts\python.exe' scripts\phase6_study.py --config configs/phase6/final.json --output 'D:\Desktop\DARWIN\artifacts\outputs' --resume 'D:\Desktop\DARWIN\artifacts\outputs\p6-4409c5991c8b'
```

This particular run has completed, so the command correctly refuses to resume it. For any future incomplete run substitute its printed snapshot and result directories; source and configuration must still match its manifest.
