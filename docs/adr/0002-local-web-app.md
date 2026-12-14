# ADR-0002: Local web application, not desktop (for now)

**Status:** accepted · 2026-12-14

## Decision
VIGIL runs as a local web app: the API listens on `127.0.0.1` and the UI is opened in the browser.
No desktop shell (Tauri/Electron) is built now. Packaging with Tauri will be reconsidered at the
end of the project.

## Rationale
Fastest to build and debug, and keeps the door open to a multi-user server deployment.
The strict frontend/API separation means a desktop wrapper can be added later without
changing business code.

## Consequences
No `desktop/` folder yet. If desktop packaging is chosen later: random local port plus a shared
token, SQLite in the user data directory, and consider encrypting the database (SQLCipher).
