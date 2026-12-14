# VIGIL

**Vulnerability Identification, Gathering & Inspection Log** — a local web app to organise and track
information gathered during **authorised** penetration tests and security assessments.
It records data; it never scans or exploits anything.

Status: **Phase 4 (dashboard and reporting)**: accounts, projects, scope targets, hosts and ports/services with history, vulnerabilities, findings, evidence (text and safe file uploads), Markdown notes, an activity log, a project dashboard, global search and JSON/CSV export. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

## Requirements
Python 3.12+, Node.js 20+.

## Run (local, single process)

Build the frontend once and let FastAPI serve it:

```powershell
cd frontend; npm install; npm run build; cd ..
cd backend
py -3.12 -m venv .venv
.\.venv\Scripts\pip install -e ".[dev]"
.\.venv\Scripts\alembic upgrade head
.\.venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open http://127.0.0.1:8000. On first start the app shows **Initial setup** to create the administrator
account (only possible while no account exists). The data (SQLite database, secret key) lives in `data/`.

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

After changing the API, regenerate the frontend types: `cd frontend; npm run api:types`.

## Tests

```powershell
cd backend; .\.venv\Scripts\pytest
cd frontend; npm test
```

## Language
The UI is available in Spanish (Spain) and English; switch it from the top bar.
