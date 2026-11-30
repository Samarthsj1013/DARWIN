# Application verification — work in progress

```powershell
.\.venv\Scripts\python.exe -m pytest
.\.venv\Scripts\python.exe -m pip check
.\.venv\Scripts\python.exe -m ruff check .
.\.venv\Scripts\python.exe -m ruff format --check .
Set-Location frontend
npm run lint
npm run typecheck
npm test
npm run build
npm run smoke
```

The browser smoke expects both local servers and Chrome at its hardcoded Windows installation path. It saves screenshots in a fresh ignored `artifacts/phase9/browser-*` directory. It checks nine-page navigation, unauthorized replay and a mobile capture, not all 18 required end-to-end workflows. The separate `node e2e/workflows.mjs` runs explicitly authorized synthetic jobs and creates fresh artifacts; its results must be inspected before claiming it passed. See `PHASE_9_VERIFICATION.md` for actual results.
