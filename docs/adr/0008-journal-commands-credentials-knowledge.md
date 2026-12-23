# ADR-0008: Journal, command library, credentials and bundled knowledge base

**Status:** accepted · 2026-12-18 · credentials-in-reports rule partially superseded by ADR-0009

## Decisions
* **`journal` is a new module**, separate from `activity` (the automatic, read-only change log).
  Entries are written by the user. Links to assets are real FKs (SET NULL) plus text snapshots.
* **Categories are a string** (12 built-ins, any custom text allowed) so they stay extensible without a table.
* **Commands are documentation, never executed.** No endpoint or button runs anything.
* **Credentials are stored in plain text**, approved by the user for a local lab tool. Encryption was
  rejected: the key would sit beside the database, adding ceremony without protection. Mitigations:
  masked UI, never logged to activity, not searchable by secret, excluded from exports and the PDF.
* **The knowledge base is static, bundled and bilingual**; no external lookups, hidden until a help
  button is pressed. "Save to my library" is the only bridge to project data.

## Consequences
Anyone with the database file reads the credentials. Adding a tool to the KB is a code change
(one file in `frontend/src/knowledge/tools/`). The JSON export and the PDF report include the journal (the PDF omits command output) and saved commands; credentials are never exported.
