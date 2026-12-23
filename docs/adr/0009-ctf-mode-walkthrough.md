# ADR-0009: CTF mode, flags and a browser-printed walkthrough report

**Status:** accepted · 2026-12-21 · partially supersedes ADR-0008 (credentials in reports)

## Context
VIGIL is mostly used to learn on lab/CTF machines (HackTheBox, TryHackMe). The user wants to keep
the process followed on each machine as notes, printed like the published write-ups (synopsis,
skills, enumeration, foothold, privilege escalation) with commands, output and screenshots, and to
record where and how each flag was found.

## Decisions
* **CTF is a flag on the project**, not a new project type: `is_ctf` plus machine details
  (platform, difficulty, OS, author, synopsis, skills required/learned) as nullable/defaulted columns
  on `projects`. Every existing feature keeps working unchanged.
* **Flags are their own table** (`ctf_flags`: kind user/root/other, name, value, location, method,
  captured_at, optional host and journal entry, both SET NULL). The value is stored in plain text
  like credentials (ADR-0008) and never written to the activity log.
* **The walkthrough is built from the journal.** Each entry is a sub-section; its category picks the
  section (mapping in `report/walkthrough.py`, mirrored for the legend in `WalkthroughPage.tsx`).
  `journal_entries.in_report` (default true) lets the user leave noise out without deleting it.
* **The browser renders and prints it**, not the server. `GET /projects/{id}/walkthrough` returns
  structured data; the page renders Markdown and inline screenshots and the user prints to PDF
  ("Save as PDF"). The dependency-free PDF writer of ADR-0007 cannot embed images or Markdown, and a
  server-side HTML-to-PDF engine would be a heavy new dependency. The document asks for
  `print-color-adjust: exact` so terminal blocks stay dark; browsers that ignore it need "Background
  graphics" in the print dialog. Opening the walkthrough is a page view and is not audited (unlike the
  ADR-0007 PDF download, which is a file leaving the app).
* **Credentials may appear in the walkthrough** behind an explicit option (default on only for CTF
  projects). This supersedes the ADR-0008 rule "credentials never appear in a report" for this
  report only; the JSON export and the ADR-0007 PDF still exclude them. Flag values are hidden by
  default and shown only when the option is ticked; while hidden, any recorded flag value found in
  entry text (command, output, notes) is replaced by "[flag redacted]".
* **Flags are part of the JSON export** (they are the user's own study data, like the journal);
  credentials remain excluded.
* **Database session commits before the response** (`Depends(get_db, scope="function")`). With the
  FastAPI default ("request") the commit ran after the response was sent, so the client's immediate
  refetch could read stale data (items "appearing only after a reload").

## Consequences
A printed walkthrough can contain credentials and flags if the user ticks those options: it is a
personal study document. Printing quality depends on the browser (tested with Chromium). The
category-to-section mapping lives in two places and is covered by tests on both sides.
