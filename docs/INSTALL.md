# Installation / Instalación

VIGIL runs on your own machine: a Python backend that listens on `127.0.0.1` and a web UI you open in
the browser. Nothing leaves your computer. / VIGIL se ejecuta en tu equipo: un backend Python que
escucha en `127.0.0.1` y una interfaz web en el navegador. Nada sale de tu equipo.

## Requirements / Requisitos

* Python 3.12+ and Node.js 20+ (22 recommended).
* Windows, macOS or Linux. The commands below are for PowerShell; on macOS/Linux use `source
  .venv/bin/activate` and drop `.exe`/`Scripts` accordingly.

## Install and run / Instalar y arrancar

```powershell
cd frontend
npm install
npm run build
cd ..\backend
py -3.12 -m venv .venv
.\.venv\Scripts\pip install -e ".[dev]"
.\.venv\Scripts\alembic upgrade head
.\.venv\Scripts\uvicorn app.main:app --host 127.0.0.1 --port 8000
```

Open <http://127.0.0.1:8000>. The first time, the app asks you to create the administrator account
(minimum 12-character password); this is only possible while no account exists.
La primera vez, la aplicación te pide crear la cuenta de administrador (contraseña de al menos 12
caracteres); solo es posible mientras no exista ninguna cuenta.

## After an update / Tras actualizar

```powershell
cd frontend; npm install; npm run build; cd ..\backend
.\.venv\Scripts\pip install -e ".[dev]"
.\.venv\Scripts\alembic upgrade head
```

Make a backup first (see [OPERATIONS.md](OPERATIONS.md)). / Haz antes una copia de seguridad.

## Configuration / Configuración

Environment variables with the `VIGIL_` prefix, or a `.env` file at the repository root (copy
`.env.example`). The ones you may care about:

| Variable | Default | Meaning |
|---|---|---|
| `VIGIL_DATA_DIR` | `<repo>/data` | SQLite database, attachments, generated secret key |
| `VIGIL_ALLOWED_HOSTS` | `["127.0.0.1","localhost","[::1]"]` | Accepted `Host` headers (anti DNS-rebinding) |
| `VIGIL_MAX_UPLOAD_MB` | `25` | Largest evidence file |
| `VIGIL_ENVIRONMENT` | `development` | `production` hides the API docs |
| `VIGIL_SECRET_KEY` | generated | Leave empty to generate and store one in the data directory |

**Do not expose VIGIL to a network** without HTTPS and a reverse proxy: it is designed as a local,
single-user tool. / **No expongas VIGIL en una red** sin HTTPS y un proxy inverso.

## Troubleshooting / Problemas habituales

* *"frontend build missing"* or a blank page: run `npm run build` in `frontend/`.
* *Invalid host header* (400): you opened the app with an address not listed in `VIGIL_ALLOWED_HOSTS`.
* *`secret.key is empty or too short`*: delete `data/secret.key` (this signs everyone out).
* Migrations fail: restore your last backup and report the message; never edit the database by hand.
