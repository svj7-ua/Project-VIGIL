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
| `backend/app/core` | settings, DB engine, error handling, security primitives, middleware |
| `backend/app/shared` | enums and reusable ORM mixins |
| `backend/app/modules/*` | domain modules (`models.py` today; services/routers from Phase 2) |
| `backend/app/models.py` | imports every model so metadata is complete (Alembic, tests) |
| `backend/migrations` | Alembic migrations (`0001` = full initial schema) |
| `backend/tests` | pytest: smoke + database integrity (runs against the migrated schema) |

## Frontend layout

| Path | Purpose |
|---|---|
| `frontend/src/app` | router, layout, navigation |
| `frontend/src/components` | reusable UI components |
| `frontend/src/i18n` | i18next setup and `locales/{es-ES,en}/<namespace>.json` |
| `frontend/src/lib` | API client, locale-aware formatters |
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
* **Attachment files on disk** are not removed by `ON DELETE CASCADE`. Phase 3 stores them under
  `attachments/<project_id>/` and deletes the folder after a project is deleted; deleting evidence
  must delete its attachment too. Validate `evidence.attachment_id RESTRICT` on PostgreSQL before
  declaring PostgreSQL supported (only SQLite is tested today).
* **The strict CSP applies to API responses only.** In Phase 2 FastAPI will serve `frontend/dist`
  behind the same middleware so the SPA gets it too.
* `targets.value` is `String(2048)` inside a unique index: too long for a PostgreSQL btree key with
  multibyte text. Reduce or hash before PostgreSQL support.
* `audit_log` is append-only by convention, and loses the actor when a user is deleted
  (`SET NULL`). Phase 2: copy the username into the row; consider triggers against UPDATE/DELETE.
* The expression index `uq_tags_project_id_name_lower` is written by hand in the migration:
  Alembic cannot autogenerate or compare it on SQLite.

## Security model

* Passwords: Argon2id. Sessions/CSRF tokens: 256-bit random, only SHA-256 hashes stored.
* Cookie `HttpOnly`, `SameSite=Strict`; CSRF token header on state-changing requests (Phase 2).
* Strict CSP and other security headers on every API response, including 500s; `Cache-Control: no-store` on `/api`.
* `Host` header allow-list (`VIGIL_ALLOWED_HOSTS`) against DNS rebinding of the local API.
* Secret key: min. 32 chars; the generated one is created atomically with mode 0600.
* SQL injection: ORM / bound parameters only. XSS: React escaping, no raw HTML, Markdown without HTML.
* Uploads (Phase 3): size limit, extension allow-list + magic bytes, random on-disk name, served as attachment.
* Secrets: environment / `.env` (ignored by git); secret key generated on first start.
* Data is sensitive: `data/` is git-ignored.

## Roadmap

1. **Foundation** (this phase): skeleton, schema + migration, i18n infrastructure, tests.
2. Core: authentication, layout, projects, targets/hosts, ports/services with history.
3. Assessment: vulnerabilities, findings, evidence/attachments, notes, activity timeline.
4. Dashboard, search/filters, JSON/CSV export.
5. Testing and hardening, installation docs.
6. (Optional, later) desktop packaging with Tauri.
