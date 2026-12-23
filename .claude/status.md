# Status

_Last updated: 2026-12-23_

## Current goal
Present VIGIL as a portfolio project: README explaining the app, its UI, how to build it and how AI agents were used.

## Done
- README rewritten for the portfolio (features with screenshots, architecture, build steps, AI agent workflow).
  Screenshots are reused from `docs/guide/img/` (demo data).
- Build steps verified in a clean clone on Windows (npm ci, build, venv, migrations, server start).
- Checks on 2026-12-23: backend pytest 325, vitest 124, Playwright 13, ruff and tsc clean.
- CTF mode, flags, walkthrough report, screenshot uploads and commit-before-response are merged into `main`
  (design 002, repo ADR-0009). User guide: `docs/guide/VIGIL-User-Guide.pdf`.

## In progress
- Nothing.

## Next
- Optional: global search over journal and flags; e2e (Playwright) for journal paste and walkthrough print.
- Optional: keep the agent definitions in the repo (`.claude/agents/`) so README readers can open them.

## Blockers / notes
- The README states test counts and the number of reviewer runs; update them when they change.
- The category-to-section mapping exists in `report/walkthrough.py` and `WalkthroughPage.tsx`; tests cover both.
