# ADR-0007: Read-only archive, service CVEs, appearance and PDF report

**Status:** accepted · 2026-12-15

## Decisions
* **Archive = read-only**, enforced in the `ProjectEditor` dependency so no route can forget it. The
  previous status is stored (`status_before_archive`) so un-archiving is lossless.
* **CVEs live on the service** (JSON list) for "this version is known to be vulnerable", next to the
  existing Vulnerability entity for confirmed, scored issues. No external lookups (no network calls).
* **Appearance is per browser** (localStorage + CSS variables): instant, no flash, no schema.
* **PDF with a small in-house writer** instead of a library: installing a dependency was not approved in this session
  and the needs (text, headings, tables) are small. Swapping in a library later only touches `report/`.

## Consequences
Images are not embedded in the report (listed by name). Helvetica widths are approximated, so wrapping
can differ slightly from a typeset PDF. Text outside Windows-1252 is shown as "?".
