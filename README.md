# VIGIL

**Vulnerability Identification, Gathering & Inspection Log** — a local web app to organise and track
information gathered during **authorised** penetration tests and security assessments.
It records data; it never scans or exploits anything.

Status: **Phase 1 (foundation)**. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Requirements
Python 3.12+, Node.js 20+.

## Run (development)

Backend (PowerShell, from the repo root):

```powershell
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\pip install -e ".[dev]"
.\.venv\Scripts\alembic upgrade head
.\.venv\Scripts\uvicorn app.main:app --reload
```

Frontend (second terminal):

```powershell
cd frontend
npm install
npm run dev
```

Open http://127.0.0.1:5173 (the Vite dev server proxies `/api` to the backend on port 8000).
API docs (development only): http://127.0.0.1:8000/api/docs

## Tests

```powershell
cd backend; .\.venv\Scripts\pytest
cd frontend; npm test
```

## Language
The UI is available in Spanish (Spain) and English; switch it from the top bar.
