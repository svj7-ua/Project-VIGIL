# Status

_Last updated: 2026-12-21_

## Current goal
Learning-focused CTF workflow: CTF mode, flags, HTB-style walkthrough report, screenshot uploads and the
"needs a reload" fix. Governed by `.claude/docs/design/002-ctf-walkthrough.md` and repo `docs/adr/0009`.

## Done
- Stale UI fixed at the root: `DbSession` uses `Depends(get_db, scope="function")`, so the commit
  happens before the response is sent (the FastAPI default committed after it).
- Screenshots: paste (Ctrl+V, skipped when the clipboard has text), drag and drop, thumbnails, images
  inline on journal cards, upload size limit for journal attachments.
- CTF mode on projects (platform, difficulty, OS, author, synopsis, skills) + migration 0006.
- Flags module (`/projects/{id}/flags`), Flags page, "Record flag" from a journal entry; flags in the
  JSON export.
- Walkthrough page (`/walkthrough`, `GET /projects/{id}/walkthrough`), printed to PDF by the browser;
  flag values redacted in free text unless shown; `in_report` per journal entry.
- Reviewer findings applied (redaction, print CSS scoped to the walkthrough, print-color-adjust, paste vs
  text, flag host inheritance, empty CTF fields on create, export). Walkthrough views not audited (documented).
- Checks: backend pytest + ruff green, vitest 124 passing, tsc clean, vite build OK.
- User guide: `docs/guide/VIGIL-User-Guide.pdf` (source `docs/guide/guide.html` + `docs/guide/img/`).

## In progress
- Nothing.

## Next
- User: commit, then run `vigil.ps1 actualizar` to rebuild and apply migration 0006 to the real install.
- Optional: global search over journal and flags; e2e (Playwright) for journal paste and walkthrough print.

## Blockers / notes
- Nothing committed (user commits). The guide PDF was rendered with Playwright from scratch data.
- The category-to-section mapping exists in `report/walkthrough.py` and `WalkthroughPage.tsx`; tests cover both.
