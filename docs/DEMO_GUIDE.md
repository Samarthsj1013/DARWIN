# Local demonstration — work in progress

From the repository root in PowerShell, with Python 3.12 and Node.js installed:

```powershell
.\.venv\Scripts\python.exe -m pip install -r requirements-lock.txt
.\.venv\Scripts\python.exe -m pip install --no-deps --no-build-isolation -e .
Set-Location frontend
npm ci --legacy-peer-deps
Set-Location ..
```

Start the backend in one terminal:

```powershell
.\.venv\Scripts\python.exe -m uvicorn darwin.application.api:app --host 127.0.0.1 --port 8765
```

Start the frontend in a second terminal:

```powershell
Set-Location frontend
npm run dev -- --port 5178 --strictPort
```

Open `http://127.0.0.1:5178/`; API health is `http://127.0.0.1:8765/api/v1/health`. These ports were chosen because 8000, 5173 and 5174 were already occupied on the verification machine. Local synthetic jobs require an explicit authorization in the interface. A complete reproducible all-engine demo command is still pending. Do not use the local service as a public deployment.
