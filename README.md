# VIGIL

[![CI](https://github.com/svj7-ua/Project-VIGIL/actions/workflows/ci.yml/badge.svg)](https://github.com/svj7-ua/Project-VIGIL/actions/workflows/ci.yml)

**Vulnerability Identification, Gathering & Inspection Log**: a local web app for documenting
**authorised** penetration tests and CTF machines, from the first Nmap scan to the final report.
It records and organises data. It never scans, exploits or executes anything.

**Stack:** Python 3.12, FastAPI, SQLAlchemy 2, Alembic, SQLite · React 18, TypeScript, Vite, Tailwind CSS 4 ·
pytest, Vitest, Playwright, GitHub Actions

I built VIGIL with **Claude Code and a small team of specialised AI agents**.
[How I used AI agents](#how-i-used-ai-agents) explains the process and links to the evidence in this repository.

![Host page with its open ports, services and linked journal entries](docs/guide/img/05-host-detail.png)

## What it does

| | |
|---|---|
| **Import Nmap results.** Preview the XML, choose the hosts and merge them without overwriting manual notes. | **Keep a journal.** Record commands, output and pasted screenshots, linked to hosts, ports and findings. |
| ![Nmap import dialog](docs/guide/img/06-nmap-import.png) | ![Journal entries with inline screenshots](docs/guide/img/08-journal-screenshots.png) |
| **Look up tools offline.** A built-in reference covers 10 common tools, with commands to copy. | **Generate a walkthrough.** Turn the journal into a HackTheBox-style write-up and print it to PDF. |
| ![Tool knowledge base](docs/guide/img/15-tools.png) | ![Walkthrough report](docs/guide/img/16-walkthrough.png) |

It also includes:

- Vulnerabilities and findings with CVSS, CVE references and file evidence
- Port history, so you can see what changed between scans
- Flags, credentials and a reusable command library
- A project dashboard, global search, JSON/CSV export and a PDF report
- Spanish and English interface, light and dark modes

The [illustrated user guide (PDF)](docs/guide/VIGIL-User-Guide.pdf) covers every screen. All screenshots use demo data.

## How it works

```mermaid
flowchart LR
    UI["React SPA"] -->|JSON over HTTP| R["Router<br/>HTTP and access checks"]
    subgraph API["FastAPI on 127.0.0.1"]
        R --> S["Service<br/>business rules"]
        S --> D["Data access<br/>SQLAlchemy"]
    end
    D --> DB[("SQLite")]
    S --> F["Attachments on disk"]
```

1. Create a project and, optionally, define its authorised scope.
2. Add hosts by hand or import them from an Nmap XML file.
3. Record what you try in the journal, and link vulnerabilities, findings and evidence to the affected assets.
4. Export the data, download the PDF report or print the walkthrough.

FastAPI serves both the API and the compiled frontend, so the installed app is a single local process. Each backend
domain has its own module, and the frontend's API types are generated from the OpenAPI schema.

Because the app handles sensitive data and untrusted files, security is part of the design:

- Uploads must match both an extension allow-list and their actual content.
- Nmap XML is parsed with DTDs and entities disabled.
- A strict Content Security Policy, a `Host` allow-list and same-origin checks protect the local API.

By default there is no sign-in, and stored credentials are not encrypted. VIGIL is meant for one user on one machine,
not for a shared network. [SECURITY.md](docs/SECURITY.md) lists each control, the test that covers it and the known limits.

## Build and run

You need **Git**, **Python 3.12+** and **Node.js 20+**.

```powershell
git clone https://github.com/svj7-ua/Project-VIGIL.git
cd Project-VIGIL
```

### Windows, with the launcher

The launcher's commands are in Spanish: `instalar` installs and builds everything, and `iniciar` starts the app and
opens the browser. It needs `python` and `npm` on your `PATH`.

```powershell
.\scripts\VIGIL.bat instalar
.\scripts\VIGIL.bat iniciar
```

### Windows, step by step

```powershell
# 1. Compile the frontend into frontend/dist
cd frontend
npm ci
npm run build

# 2. Install the backend and create the database
cd ..\backend
py -3.12 -m venv .venv
.\.venv\Scripts\pip install -e ".[dev]"
.\.venv\Scripts\alembic upgrade head

# 3. Start VIGIL
.\.venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 8000
```

### Linux and macOS

```bash
(cd frontend && npm ci && npm run build)
cd backend
python3.12 -m venv .venv
.venv/bin/pip install -e ".[dev]"
.venv/bin/alembic upgrade head
.venv/bin/uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000>. The database and attachments are stored in `data/`, which Git ignores.

### Development mode

After the installation above, run the backend and frontend in separate terminals, both with live reload:

```powershell
cd backend; .\.venv\Scripts\uvicorn app.main:app --reload
```

```powershell
cd frontend; npm run dev
```

Open <http://127.0.0.1:5173>. The API documentation is at <http://127.0.0.1:8000/api/docs>. After changing the API,
run `npm run api:types` in `frontend/` to regenerate the TypeScript types.

### Tests

| Suite | Tests | Command |
|---|---|---|
| Backend (pytest) | 325 | `cd backend; .\.venv\Scripts\pytest` |
| Frontend (Vitest) | 124 | `cd frontend; npm test` |
| End to end (Playwright) | 13 | `cd e2e; npm ci; npx playwright install chromium; npx playwright test` |

The end-to-end suite needs the compiled frontend and runs on a temporary database, never on your data. CI runs all three
suites on every push, along with linting, type checking and dependency audits.

## How I used AI agents

I used Claude Code as a development team with defined roles, not as autocomplete. I set the goals and made the product
decisions, and the agents did most of the implementation. Each role runs on the cheapest model that can do it well:

| Role | Model | Responsibility | Access |
|---|---|---|---|
| Planning | Claude Opus | Architecture, design documents and difficult decisions | Main session |
| Implementation | Claude Sonnet | Code, tests, migrations and debugging | Main session |
| `reviewer` agent | Claude Opus | Independent review of correctness, security and design | Told not to edit; reports findings |
| `inspector` agent | Claude Haiku | Finding and summarising code | Read-only tools |
| `devlog-writer` agent | Claude Haiku | Short session summaries | Writes the devlog |

```mermaid
flowchart LR
    A["Goal and constraints<br/>(me)"] --> B["Design doc or ADR"]
    B --> C["Implementation<br/>and tests"]
    C --> D["Independent review<br/>(reviewer agent)"]
    D -->|findings| C
    D -->|approved| E["CI and merge"]
```

**Independent review.** The reviewer starts without the implementation conversation, so it judges the code rather than
the reasoning behind it. It ran 10 times: once for each of the five build phases and once for each major feature after them.

**Findings become tests.** The first review alone led to a dedicated
[regression suite](backend/tests/test_review_regressions.py), which now has 21 test functions. A later review helped
harden the walkthrough so that hidden flag values are also removed from command output and notes.

**Context lives in the repository.** Agents don't remember earlier sessions, so each one starts from a short
[status file](.claude/status.md) and a [code map](.claude/map.md) instead of exploring the project again. This saves
tokens and keeps the work consistent.

**Decisions are written down.** [Nine ADRs](docs/adr) and the [design documents](.claude/docs/design) record what was
chosen and why. For example, [ADR-0008](docs/adr/0008-journal-commands-credentials-knowledge.md) explains why encrypting
stored credentials was rejected: the key would sit beside the database and add no real protection.

### Example: finding the cause, not the symptom

New items sometimes appeared only after reloading the page. Refetching again in the frontend would have hidden the problem.
The real cause was in the backend: by default, FastAPI let the database commit run *after* sending the response, so the next
request could read old data. The fix was [one dependency setting](backend/app/core/deps.py), backed by a
[test](backend/tests/test_ctf_walkthrough.py) and recorded in [ADR-0009](docs/adr/0009-ctf-mode-walkthrough.md).

## Documentation

[Installation](docs/INSTALL.md) · [Usage](docs/USAGE.md) · [Architecture](docs/ARCHITECTURE.md) ·
[Security](docs/SECURITY.md) · [Operations and backups](docs/OPERATIONS.md) · [Decision records](docs/adr)

Use VIGIL only to document systems you are authorised to test.
