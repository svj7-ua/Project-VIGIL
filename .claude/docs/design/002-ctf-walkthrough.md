# 002 — CTF mode, flags and walkthrough report

- **Status:** Implemented
- **Date:** 2026-12-21
- **ADRs:** repo docs/adr/0009-ctf-mode-walkthrough.md (partially supersedes 0008)

## Goal
Make VIGIL a learning notebook for CTF/lab machines: record the process in the journal (with
screenshots), track flags (where/how), and print a HackTheBox-style walkthrough as study notes.
Also fix: screenshots hard to attach, and new items not appearing until reload.

## Scope
- In: project CTF fields, `ctf_flags`, `journal_entries.in_report`, walkthrough endpoint + page (print
  to PDF), paste/drop screenshots, inline images on journal cards, DB commit before response, user guide.
- Out: server-side PDF with images, global search over the journal, flags in JSON export, Markdown/zip
  export of the walkthrough.

## Design
- Backend: migration 0006; `modules/flags` (CRUD, project-scoped, value never logged);
  `report/walkthrough.py` (`SECTIONS` category->section map, `build_walkthrough`) behind
  `GET /projects/{id}/walkthrough`; `core/deps.DbSession` uses `scope="function"`; journal attachment
  path added to `core/limits.UPLOAD_PATH`.
- Frontend: `features/ctf` (FlagForm, FlagsPage, WalkthroughPage with `WalkthroughDocument`,
  `Terminal`, `sectionOf`); JournalForm paste/drop/thumbnails/`in_report`; JournalEntryCard inline
  images + "Record flag"; ProjectForm CTF fieldset; `.wt-*` paper styles and `@media print` rules in
  `styles/index.css` (Layout chrome has `no-print`); i18n namespace `ctf`.
- Guide: `docs/guide/guide.html` + `img/` rendered to `docs/guide/VIGIL-User-Guide.pdf` with Playwright.

## Implementation plan
1. Backend models/migration/flags/walkthrough + tests (`tests/test_ctf_walkthrough.py`) — done
2. Frontend features + i18n + tests (`features/ctf/Ctf.test.tsx`) — done
3. Docs: ADR-0009, USAGE, user guide PDF — done

## Open questions
- Should the walkthrough also export to Markdown + images (zip) for Obsidian-style notes?
- Global search over journal entries and tags.
