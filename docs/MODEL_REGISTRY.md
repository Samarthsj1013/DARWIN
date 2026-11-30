# Model registry (research simulation)

`darwin.registry.store.Registry` stores versions and a simulation-only active pointer in SQLite. It has no link to a production serving process. The caller supplies a trusted artifact root and a separate database path. Tables are `models` (immutable identity, parent, path, checksum and JSON metadata), `states`, `validations`, `requests`, `pointer` and `audit`. SQLite foreign keys constrain parents; model, validation and audit update/delete triggers guard ordinary writes. This is application-level protection, not a hostile-administrator security boundary.

Use the CLI from PowerShell with a pre-existing trusted artifact directory, metadata, evidence and policy JSON files. Substitute actual values and use a fresh database:

```powershell
$db = '.\artifacts\outputs\simulation.sqlite'
$root = '.\artifacts\outputs\trusted-models'
.\.venv\Scripts\python.exe -m darwin.registry.cli --database $db --artifact-root $root list
.\.venv\Scripts\python.exe -m darwin.registry.cli --database $db --artifact-root $root register model-v1 "$root\model.joblib" .\metadata.json
.\.venv\Scripts\python.exe -m darwin.registry.cli --database $db --artifact-root $root validate model-v1 .\evidence.json
.\.venv\Scripts\python.exe -m darwin.registry.cli --database $db --artifact-root $root inspect model-v1
.\.venv\Scripts\python.exe -m darwin.registry.cli --database $db --artifact-root $root lineage model-v1
.\.venv\Scripts\python.exe -m darwin.registry.cli --database $db --artifact-root $root verify model-v1
.\.venv\Scripts\python.exe -m darwin.registry.cli --database $db --artifact-root $root validations model-v1
.\.venv\Scripts\python.exe -m darwin.registry.cli --database $db --artifact-root $root request promote model-v1 operator 'research simulation' .\policy.json
.\.venv\Scripts\python.exe -m darwin.registry.cli --database $db --artifact-root $root decide REQUEST_ID operator approve
.\.venv\Scripts\python.exe -m darwin.registry.cli --database $db --artifact-root $root execute REQUEST_ID operator
.\.venv\Scripts\python.exe -m darwin.registry.cli --database $db --artifact-root $root request rollback PREVIOUS_MODEL operator 'rollback simulation' .\policy.json
.\.venv\Scripts\python.exe -m darwin.registry.cli --database $db --artifact-root $root history
.\.venv\Scripts\python.exe -m darwin.registry.cli --database $db --artifact-root $root audit
.\.venv\Scripts\python.exe -m darwin.registry.cli --database $db --artifact-root $root export .\artifacts\outputs\registry-export.json
```

Replace `REQUEST_ID` with the returned ID. A rollback request requires its own approval and execute calls. Use `reject` instead of `approve` to reject a request. Export refuses to overwrite an existing file. See [promotion policy](PROMOTION_POLICY.md) for evidence and [security](REGISTRY_SECURITY.md) for trust limits. The implementation remains under Phase 7 verification; see [status](IMPLEMENTATION_STATUS.md).
