# VIGIL — Architecture

VIGIL (Vulnerability Identification, Gathering & Inspection Log) is a **local web application**
for tracking authorised penetration tests: projects, targets, hosts, ports, services,
vulnerabilities, findings, evidence, notes and activity. It records information; it never
executes commands or scans anything.

## Overview

```
React SPA ──HTTP/JSON (cookie session + CSRF header)──▶ FastAPI
                                                        │
        modules/<domain>/router.py      HTTP, auth, serialisation
              ▼
        modules/<domain>/service.py     business rules, activity events
              ▼
        modules/<domain>/repository.py  data access (SQLAlchemy)
              ▼
        SQLite (PostgreSQL-compatible)  + attachments on disk (outside web root)
```

* **Local first.** The API listens on `127.0.0.1`. Desktop packaging is deferred (ADR-0002).
* **Backend modules by domain.** Each module owns `models`, `schemas`, `repository`, `service`
  and `router`. Business logic lives in services and knows nothing about HTTP or React.
* **Errors are codes, not text** (ADR-0003): `{"error": {"code": "port.duplicate", "params": {}}}`.
* **i18n** (ADR-0004): Spanish (Spain) and English, switchable at runtime.

## Backend layout

| Path | Purpose |
|---|---|
| `backend/app/core` | settings, DB engine, errors, security primitives, middleware, request deps (`deps.py`), login rate limiter, SPA serving (`spa.py`) |
| `backend/app/shared` | enums, ORM mixins, input validators (IP/CIDR/domain/URL/CVE/CWE), pagination, persistence helpers |
| `backend/app/modules/*` | domain modules: `models`, `schemas`, `repository`, `service`, `router`. Implemented: `auth`, `projects`, `targets`, `hosts`, `ports`, `vulnerabilities`, `findings`, `evidence`, `notes`, `activity`, `dashboard`, `search`, `export`, plus the `audit` writer |
| `backend/app/models.py` | imports every model so metadata is complete (Alembic, tests) |
| `backend/migrations` | Alembic migrations (`0001` = full initial schema) |
| `backend/tests` | pytest: auth, authorisation, validators, cross-table rules, port history, SPA serving, schema integrity |
| `backend/scripts` | `dump_openapi.py` (feeds the frontend type generator) |

## Frontend layout

| Path | Purpose |
|---|---|
| `frontend/src/app` | router, session gate, layout, navigation |
| `frontend/src/features` | one folder per feature: `auth`, `projects`, `hosts`, `ports`, `vulnerabilities`, `findings`, `activity`, `dashboard`, `search`, `settings` |
| `frontend/src/components` | reusable UI (`ui/`: Button, Field, Modal, DataTable, Badge...) |
| `frontend/src/i18n` | i18next setup and `locales/{es-ES,en}/<namespace>.json` |
| `frontend/src/lib` | API client (CSRF, 401 handling), error translation, formatters, `api-types.ts` generated from the OpenAPI schema (`npm run api:types`) |
| `frontend/src/styles` | Tailwind theme tokens (dark by default, teal accent) |

## Data model

All main tables have a UUID `id`, `created_at` and `updated_at`.

* **Identity/security:** `users`, `user_sessions` (token hashes only), `audit_log` (append-only).
* **Project:** `projects`, `project_members` (role; only `owner` used until multi-user).
* **Assets:** `targets` (authorised scope), `hosts` (`target_id`, `parent_host_id`), `tags` + `host_tags`,
  `ports` (current state, unique per host+number+protocol), `port_observations` (immutable history),
  `services` (1:1 with a port).
* **Assessment:** `vulnerabilities` (host, optional port; service derived from the port),
  `findings`, `finding_assets`, `finding_vulnerabilities`, `evidence`, `attachments`.
* **Notes/activity:** `notes` (real FKs, at most one target), `activity_events`
  (polymorphic on purpose so history outlives deleted entities).

Integrity rules enforced **in the database** (CHECK/UNIQUE/FK), covered by tests: port range 1–65535,
CVSS 0–10, project end ≥ start, host has an address or hostname, evidence has exactly one parent,
notes have at most one target, naive datetimes rejected. Rules that span tables (a port belongs to
the vulnerability's host; a host belongs to the project) are enforced by the service layer.

Enums are stored as `VARCHAR` + CHECK (not native DB enums) with language-neutral codes.

### Known limitations (decided after the Phase 1 review)

Tracked here so they are handled in the phase that makes them reachable:

* **Cross-table consistency is a service-layer rule** (a port belongs to the vulnerability's host,
  a note's host belongs to the note's project, `evidence.project_id` matches its parent, host
  `target_id`/`parent_host_id` stay in the project). The database does not enforce it (it would need
  composite FKs and `SET NULL` does not combine with them). Phase 2/3 services must enforce it and
  have tests for every case.
* **Attachment files on disk** are not removed by `ON DELETE CASCADE`, so the services do it
  (Phase 3, see "Evidence and uploads"). Any new code path that deletes vulnerabilities, findings or
  evidence through a cascade must purge their attachments first (`evidence.service.purge_for_*`), as
  `delete_host` does. Validate `evidence.attachment_id RESTRICT` on PostgreSQL before declaring
  PostgreSQL supported (only SQLite is tested today).
* **Closed in Phase 5:** the upload size limit is enforced by an ASGI middleware that counts the bytes
  (`core/limits.py`, also for chunked bodies without `Content-Length`); text uploads are validated
  over the whole file; deleting a port records an activity event on its vulnerabilities; the audit log
  copies the username (migration 0002); host/vulnerability selectors use server-side search; the JSON
  export carries display names instead of internal user ids. `vigil check` verifies the cross-table
  rules above on real data.
* **Single-process login rate limiter.** The per-IP limiter and the account lockout counter protect
  one process; behind several workers the limiter would need a shared store. Lockout is in the DB.
* **History of a deleted port is kept but not browsable.** Observations survive the port
  (`port_id` becomes NULL) yet the history endpoint needs the port to exist. Add a lookup by
  `(host_id, number, protocol)` when the UI needs it.
* **Race conditions on duplicates.** Duplicate hosts and concurrent creation of the same tag are checked
  in the service, not by a DB constraint; the failed-login counter is read-modify-write. Acceptable
  for a single-user local tool; revisit before multi-user/PostgreSQL.
* **No role management UI yet.** Projects have `owner`/`editor`/`viewer` members and every route
  enforces them, but only the creator (owner) exists until a member-management screen is built.
* `targets.value` is `String(2048)` inside a unique index: too long for a PostgreSQL btree key with
  multibyte text. Reduce or hash before PostgreSQL support.
* `audit_log` is append-only by convention (no triggers against UPDATE/DELETE); it keeps the actor's
  username when the account is deleted.
* The expression index `uq_tags_project_id_name_lower` is written by hand in the migration:
  Alembic cannot autogenerate or compare it on SQLite.

## Security model

**Personal mode (default, `VIGIL_AUTH_ENABLED=false`)**: no sign-up, sign-in or sessions; requests run as one
local user and unsafe methods must be same-origin (see [ADR-0005](adr/0005-personal-mode.md)). The
account-mode controls below apply only with `VIGIL_AUTH_ENABLED=true`.

* Passwords: Argon2id. Sessions/CSRF tokens: 256-bit random, only SHA-256 hashes stored.
* Session cookie `vigil_session`: `HttpOnly`, `SameSite=Strict`, `Secure` in production. Idle (60 min) and
  absolute (12 h) expiry; changing the password signs out the other sessions.
* CSRF: synchronizer token. The `vigil_csrf` cookie is readable by the SPA, which echoes it in
  `X-CSRF-Token`; the server compares it with the hash stored in the session. Required on every
  non-GET/HEAD/OPTIONS request.
* First run: `/setup` creates the first account only while no user exists (409 afterwards). There is no
  public registration.
* Login: Argon2id, same error for unknown user / wrong password / locked account, equalised timing,
  lockout after 5 failures for 15 min, per-IP rate limit, audit-log entries.
* Authorisation: every `/projects/{id}/...` route goes through one dependency. A non-member gets 404
  (existence is not revealed); an insufficient role gets 403.
* Strict CSP and other security headers on every response, API and SPA (served by FastAPI from `frontend/dist`), including 500s; `Cache-Control: no-store` on `/api`.
* `Host` header allow-list (`VIGIL_ALLOWED_HOSTS`) against DNS rebinding of the local API.
* Secret key: min. 32 chars; the generated one is created atomically with mode 0600.
* SQL injection: ORM / bound parameters only. XSS: React escaping, no raw HTML, Markdown without HTML.
* Uploads: size limit, extension allow-list **and** magic bytes/text check that must agree, MIME decided by the server, random on-disk name, SHA-256 stored, filename sanitised (controls and bidi characters removed) and kept as metadata only. Downloads are `attachment` with `nosniff` and `CSP: default-src 'none'; sandbox`; only verified png/jpg/gif/webp may be inline, never SVG/HTML.
* References of findings/vulnerabilities reject `javascript:`/`data:`/`vbscript:`/`file:` and the UI links only http(s).
* Notes are plain text in the database and rendered as Markdown without raw HTML.
* Secrets: environment / `.env` (ignored by git); secret key generated on first start.
* Data is sensitive: `data/` is git-ignored.

## Evidence and uploads (Phase 3)

* `core/uploads.py` validates and stores a stream (`<key>.part` then rename); `core/storage.py` ties
  the files to the database transaction through `Session` events: files created in a transaction are
  deleted on rollback, and files scheduled for deletion are removed only after commit.
* Evidence hangs from exactly one finding or vulnerability; deleting either (or a host, or the
  project) purges its evidence, attachments and files.
* Severity is chosen by the assessor; the CVSS score only produces a suggestion in the form.
* Notes target at most one entity; only the author or a project owner edits them. The activity log is
  read-only and fed by the services.

## Dashboard, search and export (Phase 4)

* `GET /projects/{id}/dashboard`: counts and groupings computed with `COUNT ... GROUP BY`, always
  filtered by project (ports and services through their host). "Vulnerabilities" means *active*
  ones: remediated and false positives are excluded from the totals and the severity chart, and
  appear only in the per-status breakdown.
* Charts are plain SVG bars (`components/charts/BarList`), no charting library: three bar charts do
  not justify a dependency, SVG attributes respect the CSP (no inline styles) and every bar also
  shows its number. Bars link to lists already filtered (`/vulnerabilities?severity=high`); the
  lists read their initial filters from the URL (`useInitialParam`).
* `GET /projects/{id}/search?q=`: case-insensitive substring match (2-100 chars) over targets,
  hosts, services, vulnerabilities, findings and notes, grouped, at most `limit` hits and the real
  total per group. LIKE patterns are bound parameters with `%`/`_`/`\` escaped (`escape_like`).
* Export: `export.json` (whole project, `vigil_export_version: 1`) and
  `export/{hosts|ports|vulnerabilities|findings}.csv`. Attachment bytes and on-disk keys are never
  exported, only filename, type, size and SHA-256. CSV is UTF-8 with BOM and neutralises formula
  injection (cells starting with `= + - @ TAB CR` get a leading `'`). Any project member (viewer
  included) may export; each export is written to the audit log (`project.exported`).
* Exports are built in memory: fine for the size of a pentest; switch to streaming if projects grow
  to hundreds of thousands of rows.
* List filters read their initial value from the URL only when the page mounts: following a link to
  the same route with other parameters does not refresh them (today every link crosses routes).
* The dashboard's "Services" and "Evidence" cards link to the nearest list (`/ports`, `/findings`),
  whose totals are ports/findings, not services/evidence.
* The search has no ranking and no full-text index (LIKE scans). Fine for thousands of rows per
  project; SQLite FTS5 would be the next step.

## Roadmap

1. **Foundation** (done): skeleton, schema + migration, i18n infrastructure, tests.
2. **Core** (done): authentication, layout, projects, targets/hosts, ports/services with history.
3. **Assessment** (done): vulnerabilities, findings, evidence/attachments, notes, activity timeline.
4. **Dashboard, search/filters, JSON/CSV export** (done).
5. Testing and hardening (done): coverage, Playwright E2E, `vigil` maintenance CLI, security review,
   CI definition, installation/usage/operations docs.
6. (Optional, later) desktop packaging with Tauri.

## Nmap import

* `modules/imports`: `parser.py` (pure: bytes -> hosts/ports, `defusedxml`, hard limits of 2 048 hosts and
  20 000 ports), `scope.py` (is an IP inside the in-scope targets: a warning only), `service.py`,
  `router.py` (`POST /projects/{id}/imports/nmap/preview|apply`, editors only).
* Two steps over the same uploaded file, so the server stores nothing between them: `preview` writes
  nothing; `apply` runs in one transaction for the addresses the user chose.
* Merge rules: an existing host (same IP, preferring the same hostname) only gets its status updated and
  its OS filled in when empty; an existing port gets Nmap's state and the service fields Nmap provides
  while keeping notes, references, banner and flags. Every imported port appends a
  `PortObservation(source=import)`, changed or not. Creation and updates reuse the host/port services
  (`source` parameter), so activity and validation are the same as by hand.
* The upload size limit (`core/limits.py`) also covers these routes.

## Archived projects, CVEs, appearance and report

* `ProjectEditor` (every write route) refuses an archived project with 403 `project.archived`;
  `ProjectStatusEditor` (PATCH of the status and `POST /unarchive`) does not. While archived only the
  status can change. `projects.status_before_archive` (migration 0003) lets un-archiving restore it.
* `services.cves` (migration 0004): normalised, de-duplicated CVE ids per service; carried through Nmap
  imports, searched and exported.
* Appearance is client-side (`lib/appearance.ts`): attributes on `<html>` select CSS-variable sets in
  `styles/index.css`; no server state.
* `modules/report`: `GET /projects/{id}/report.pdf?lang=` (any role, audited). `pdf.py` is a small
  dependency-free PDF writer (standard fonts, WinAnsi); `builder.py` reads the project (all queries
  filter by project) and lays it out; user text is drawn literally, never interpreted.

## Journal, command library, credentials and knowledge base

* `modules/journal` (`journal_entries`, `journal_attachments`, migration 0005): free-form pentest log.
  Real FKs to host/port/service/vulnerability/finding/credential with ON DELETE SET NULL plus text
  snapshots (`target_label`, `port_label`) so history survives deleting an asset. `links.resolve`
  validates every link belongs to the project and derives host/service from a port. Attachments reuse
  `core/uploads` + `core/storage`. Named `journal` because `activity` is the system change log.
* `modules/commands` (`saved_commands`): name, syntax with `<PLACEHOLDER>`s, parameter list. Never executed.
* `modules/credentials` (`credentials`): plain-text secrets, see ADR-0008 and SECURITY.md.
* All three use `ProjectReader`/`ProjectEditor` (isolation, archived = read-only) and stable error codes.
* Frontend knowledge base: static, bundled TypeScript in `src/knowledge` (no network), bilingual text
  (`L = {en, es-ES}`), commands/flags language-neutral. `components/help` holds the closed-by-default
  drawer (`HelpProvider`, `HelpButton`, `HelpDrawer`); `knowledge/context.ts` maps an entity (service,
  port, OS, vulnerability) to suggested tools/topics with pure rules.

## Testing and hardening (Phase 5)

* Backend: pytest on a real SQLite database built by the migrations. Frontend: vitest +
  Testing Library. End to end: Playwright (`e2e/`), which starts its own backend on a temporary data
  directory and serves `frontend/dist`.
* `vigil` (`backend/app/cli.py`): `check` (SQLite integrity, foreign keys, cross-table rules, orphan and
  missing attachment files, optional SHA-256 verification), `backup` and `restore`. See
  [OPERATIONS.md](OPERATIONS.md).
* Security checklist and the review's results: [SECURITY.md](SECURITY.md).

### Out of scope (not built)

Member/role management UI, PostgreSQL support, PDF/HTML reports, importing scanner output other than
Nmap XML (NSE script output is not imported either),
real multi-user operation, desktop packaging.
