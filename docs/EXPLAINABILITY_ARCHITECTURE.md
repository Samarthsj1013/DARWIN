# Explainability architecture — Phase 8 in progress

The local layer separates fitted-pipeline numerical attribution (`darwin.explainability.prediction`) from allowlisted decision evidence (`darwin.explainability.evidence`) and CLI presentation. It does not train, trigger adaptation or alter a model pointer. The registry-backed CLI requires explicit trusted-artifact loading and checksum verification. Current progress and missing verification are in [implementation status](IMPLEMENTATION_STATUS.md).

Explanation records are intended for a future dashboard, but prediction/global and evidence records currently have different schemas and no API is implemented. Local caller-supplied timestamps and evidence remain assertions, not authenticated provenance.

From the project root, substitute existing local paths, a registered model ID and valid UTC cutoffs. The reference CSV must have a `timestamp` column and be wholly available at its cutoff; the observation CSV must have `timestamp` and `transaction_id`. The registry artifact root must be the trusted root used by that registry. The model's declared feature schema must match its fitted preprocessor, and its metadata must include an explicitly asserted `model_available_at` timestamp; existing Phase 7 versions without that field must be re-registered as new immutable versions with verified provenance. Outputs use exclusive creation.

The current registry check compares feature names and, for list-form metadata, ordering. It does not independently authenticate the declared preprocessing description or enforce every registered dtype; the fitted transformer remains the source of the actual numerical transformation. Callers must validate provenance and input types for their environment.

```powershell
.\.venv\Scripts\python.exe -m darwin.explainability.cli prediction --database .\artifacts\outputs\simulation.sqlite --artifact-root .\artifacts\outputs\trusted-models --model MODEL_ID --reference .\data\reference.csv --reference-id train-reference --cutoff 2020-01-02T00:00:00Z --observations .\data\observation.csv --at 2020-01-05T00:00:00Z --trust-artifact --output .\artifacts\outputs\local-explanation.json
.\.venv\Scripts\python.exe -m darwin.explainability.cli global --database .\artifacts\outputs\simulation.sqlite --artifact-root .\artifacts\outputs\trusted-models --model MODEL_ID --reference .\data\reference.csv --reference-id train-reference --cutoff 2020-01-02T00:00:00Z --observations .\data\observation.csv --at 2020-01-05T00:00:00Z --trust-artifact --output .\artifacts\outputs\global-explanation.json
.\.venv\Scripts\python.exe -m darwin.explainability.cli evidence drift --input .\incident.json --cutoff 2020-01-05T00:00:00Z --output .\artifacts\outputs\drift-explanation.json
.\.venv\Scripts\python.exe -m darwin.explainability.cli evidence candidate --input .\candidate.json --cutoff 2020-01-05T00:00:00Z --output .\artifacts\outputs\candidate-explanation.json
.\.venv\Scripts\python.exe scripts\phase8_explainability.py
.\.venv\Scripts\python.exe scripts\phase8_decisions.py
```

The evidence command also accepts `adaptation`, `memory` or `lifecycle` in place of `drift`. Candidate, adaptation and memory inputs must contain an `available_at`, `available`, `as_of` or `at` timestamp; callers must use actual availability times. Prediction and global records include grouped feature contributions. Add `--include-values` only when disclosure of raw feature values is appropriate. Local paths, model IDs and timestamps in these examples are placeholders, not supplied artifacts.
