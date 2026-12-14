# VIGIL

**Vulnerability Identification, Gathering & Inspection Log** — a local web app to organise and track
information gathered during **authorised** penetration tests and security assessments.
It records data; it never scans or exploits anything.

Status: **Phase 5 (testing and hardening)** — feature complete for a local, single-user tool: projects, scope targets, hosts and ports/services with history, vulnerabilities, findings, evidence (text and safe file uploads), Markdown notes, an activity log, a project dashboard, global search, JSON/CSV export, and the `vigil` maintenance CLI (check, backup, restore). See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

Docs: [Install](docs/INSTALL.md) · [Usage](docs/USAGE.md) · [Operations](docs/OPERATIONS.md) · [Security](docs/SECURITY.md)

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

Open http://127.0.0.1:8000. There is no sign-up or sign-in (personal mode, see [ADR-0005](docs/adr/0005-personal-mode.md)); set
`VIGIL_AUTH_ENABLED=true` to require accounts. The data (SQLite database, attachments) lives in `data/`.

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

End to end (Playwright, starts its own backend on a temporary data directory; needs `npm run build` in `frontend/` first):

```powershell
cd e2e; npm install; npx playwright install chromium; npx playwright test
```

Coverage: `pytest --cov=app` and `npm run test -- --coverage`. CI definition: `.github/workflows/ci.yml`.

## Language
The UI is available in Spanish (Spain) and English; switch it from the top bar.
