# Status

_Last updated: 2026-12-18_

## Current goal
Pentest journal, command library, credentials and tool knowledge base — governed by docs/design/001-pentest-workflow.md and repo docs/adr/0008.

## Done
- Backend: journal, commands, credentials modules + migration 0005 + tests (pytest and ruff green).
- Frontend: journal timeline/form/panel, commands library, credentials (masked), tools KB (10 tools, 5 topics), help drawer (closed by default), port detail page, wiring in nav/routes/Layout, entity integration (host, port, vulnerability, finding).
- Tests: vitest 115 passing, tsc clean, vite build OK. Docs: ARCHITECTURE, USAGE, SECURITY, ADR-0008.

## In progress
- Final review by the `reviewer` agent; fix whatever it finds.

## Next
- Optional: include journal/commands in JSON export and PDF report (credentials stay excluded); global search over journal.
- Optional: e2e (Playwright) for the new screens.

## Blockers / notes
- Nothing committed yet (user commits). No devlog (user never said yes).
- Journal/commands not in export/PDF yet — told to the user.
