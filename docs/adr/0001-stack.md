# ADR-0001: Technology stack

**Status:** accepted · 2026-12-14

## Decision
* Backend: Python 3.12, FastAPI, Pydantic v2, SQLAlchemy 2 + Alembic.
* Database: SQLite (WAL, foreign keys on) by default; schema kept PostgreSQL-compatible.
* Frontend: React 18 + TypeScript + Vite, Tailwind CSS v4, TanStack Query, react-i18next.
* Tests: pytest, Vitest + Testing Library (Playwright E2E planned for Phase 5).

## Rationale
Python has the best ecosystem for the planned security features (Nmap XML import, NVD/CVE, CVSS,
reports). FastAPI gives typed validation and OpenAPI. SQLite needs no installation for a
single-user local tool, and PostgreSQL stays one connection string away for multi-user.
React + TypeScript gives a typed, componentised UI suited to dense data screens.

## Consequences
Two toolchains (Python and Node). Mitigated by a strict API boundary and generated API types later.
