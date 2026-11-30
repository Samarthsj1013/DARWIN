# Offline adaptation research architecture

This document describes the Phase 5 memory-free engine. The separately authorized Phase 6 memory and reuse layer is described in [adaptation memory](ADAPTATION_MEMORY.md).

Detector reliability remains failed. The default request mode is observation-only. The adaptation engine is a separate explicitly invoked offline research component: observation and detector recommendations -> operator-authorized request -> label/data eligibility -> candidate generation -> later calibration and threshold selection -> independent comparison -> research recommendation. No detector calls the adaptation engine, no active-model pointer is changed, and there is no operational autonomous mode, model promotion, rollback or historical adaptation memory.

`Request` records operator, reason, trigger source, champion, permitted strategies, cutoff times, budgets, evidence and quality constraints. An experimental trigger requires both offline mode and an explicit enable flag; a detector recommendation does not itself supply authorization. The local contract is a research guard, not an identity/authentication service: a trusted caller supplies operator metadata. Accepted and rejected requests produce append-only local JSONL events, which are not tamper-proof.

The temporal builder separates historical and new fitting rows, calibration, threshold selection and later comparison by ordered event-time boundaries. Tied timestamps remain together at each boundary. For each stage, only events at least three hours old with labels arriving within their three-hour horizon and by the stage cutoff are selected. At least 90% timely-label coverage is required in each overall partition. Coverage does not separately protect recent subwindows or subgroups. Future events and unavailable labels are excluded from each stage, not treated as negatives. The recommendation function does not access final retrospective rows. Candidate fitting is executed in a simulated chronological sequence; the current implementation does not provide a resumable distributed scheduler, and rerunning a deferred experiment starts a new isolated run. This is an offline experiment, not a live job scheduler.

Artifacts are stored in unique local run directories; candidate artifacts never replace champion files. Joblib deserialization can execute code, so the CLI requires an explicit trusted-artifact flag. The before/after champion checksum is a detection check, not an OS-level immutability guarantee.

## PowerShell workflow

The following commands require an existing synthetic CSV, a trusted local champion joblib artifact and a JSON request specification. Use actual, strictly increasing UTC cutoffs and fill in a named operator and authorization reason. The spec contains the required `Request` fields: `champion_id`, `operator`, `authorization_reason`, `trigger_source`, `historical_end`, `fit_cutoff`, `calibration_cutoff`, `threshold_cutoff`, `comparison_cutoff`, `requested_at`, `permitted_strategies`, and `mode: "offline_research"`. Set `experimental_trigger_enabled: true` only for an explicitly authorized predefined research trigger. `requested_at` must be at or after the fit cutoff and before the calibration period ends.

```powershell
.\.venv\Scripts\python.exe -m darwin.adaptation.cli request .\request-spec.json .\artifacts\outputs\authorized-request.json
.\.venv\Scripts\python.exe -m darwin.adaptation.cli run .\artifacts\outputs\authorized-request.json .\data\transactions.csv .\artifacts\outputs\trusted-champion.joblib --family logistic --threshold 0.5 --observed-at "2020-02-01T00:00:00Z" --trust-artifact
.\.venv\Scripts\python.exe -m darwin.adaptation.cli inspect .\artifacts\outputs\adaptation-RUN\report.json
.\.venv\Scripts\python.exe -m darwin.adaptation.cli export .\artifacts\outputs\adaptation-RUN\report.json .\artifacts\outputs\candidate-summary.csv
.\.venv\Scripts\python.exe scripts\phase5_maturity_snapshot.py --stage development
.\.venv\Scripts\python.exe scripts\phase5_maturity_snapshot.py --stage repeat
.\.venv\Scripts\python.exe scripts\phase5_maturity_snapshot.py --stage final
```

Replace the illustrative paths, UTC timestamp, family and threshold with values for the actual experiment. Request creation and CSV export use exclusive file creation and refuse overwrites. Loading joblib runs code; the trust flag is appropriate only for a trusted local file. Run outputs use unique directories. Do not put private datasets, models or credentials in Git.
