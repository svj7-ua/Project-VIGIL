# ADR-0005: Personal mode (no sign-in) with an account-mode switch

**Status:** accepted · 2026-12-14

## Context
VIGIL is a local tool for one person. Creating an account and signing in on every session adds friction
and protects little: whoever can open the browser on the machine can read `data/` anyway.

## Decision
* `VIGIL_AUTH_ENABLED` (default `false`). Off: no sign-up, sign-in or sessions; every request runs as one
  local user (`auth.service.local_context`): the oldest active account if one exists (authorship of
  existing data is preserved), otherwise a `local` user with an unusable password.
* The `users` table, project roles, audit log and authorship stay, so nothing changes in the schema and
  there is no migration. The account/session code is kept behind the switch (and its tests run with it on).
* Without a session there is no CSRF token, so unsafe methods must be same-origin: `Sec-Fetch-Site` other
  than `same-origin`/`none`, or an `Origin` outside `allowed_hosts`, is refused (`core/deps.py`).
  `Host` allow-list and CSP are unchanged.
* `/auth/login|setup|logout|password` answer 404 `auth.disabled`; `/auth/status` reports
  `auth_required` and the UI hides the login screens, "sign out" and the password form.

* Switching to account mode later: while only the placeholder `local` user exists (or the database is
  empty) `/auth/setup` is available and turns that user into the real account, keeping authorship.
* Browsers without Fetch Metadata fall back to comparing the write's `Origin` with `Host`.

## Consequences
Any local process can use the API; documented in `docs/SECURITY.md`. Not for exposure to a network.
