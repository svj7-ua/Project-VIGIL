# Security / Seguridad

VIGIL stores sensitive assessment data. It is a **local, single-user** tool: bind it to `127.0.0.1`.
Report problems privately to the maintainer; do not open a public issue with exploit details.

## Personal mode (default) and account mode

By default there is **no sign-in**: the app runs as one implicit local user (the oldest account if the
database already has one, otherwise a user called `local`). That means **anyone who can reach
127.0.0.1:8000 on this machine can read and change your data**: use disk encryption and a locked
screen, and never publish the port. What still protects you in this mode:

* `Host` allow-list and strict CSP (as below).
* Any request (reads too) is refused when the browser says it comes from another site
  (`Sec-Fetch-Site`), so a web page you visit cannot make your VIGIL write data, trigger exports or probe
  responses. Browsers without Fetch Metadata (e.g. Safari before 16.4) fall back to comparing the
  `Origin` of writes with the `Host`. Covered by `test_personal_mode` and the E2E security spec.

Set `VIGIL_AUTH_ENABLED=true` for account mode: the controls marked *(account mode)* below apply.

## Controls and how they are checked

| Area | Control | Verified by |
|---|---|---|
| Network | Listens on 127.0.0.1; `Host` allow-list (anti DNS-rebinding) | `test_smoke`, `test_review_regressions`, E2E `security.spec` |
| Passwords *(account mode)* | Argon2; 12+ characters; login rate limit and account lockout | `test_auth`, `test_review_regressions` |
| Sessions *(account mode)* | Opaque random token, only its SHA-256 stored; HttpOnly + SameSite=Strict cookie; idle and absolute expiry; revoked on password change/logout | `test_auth`, E2E |
| CSRF | Account mode: double-submit token on every unsafe method. Personal mode: same-origin check on every unsafe method | `test_auth`, `test_personal_mode`, E2E |
| Headers | Strict CSP (`script-src 'self'`, `style-src 'self'`, no inline), `nosniff`, `frame-ancestors 'none'`, no referrer | `test_auth`, `test_review_regressions`, E2E |
| Authorisation | Every project route resolves the caller's role; non-members get 404 | per-module tests, `test_hardening` |
| Uploads | Extension allow-list **and** magic bytes must agree; whole-file UTF-8/NUL check for text; size counted by middleware (also chunked); random storage name; SHA-256 | `test_evidence`, `test_hardening` |
| Downloads | `attachment` by default; inline only for verified raster images; `CSP: default-src 'none'; sandbox` on file responses | `test_evidence` |
| Content | Markdown without raw HTML; references reject `javascript:`/`data:`/`file:`; no `dangerouslySetInnerHTML` | frontend tests, E2E |
| Nmap import | Foreign XML parsed with `defusedxml` (no DTD, entities or XXE; billion-laughs rejected); size limit plus 2 048 hosts / 20 000 ports; values clipped and control characters removed; editors only; preview writes nothing; all-or-nothing apply | `test_import_nmap`, E2E |
| PDF report | Own writer, no third-party parser; text is escaped and re-encoded (control characters removed); same access rule as exports; audited; `CSP: default-src 'none'; sandbox` | `test_report_pdf`, E2E |
| Archived project | Read-only enforced by the server on every write route, not just hidden in the UI | `test_archived_projects` |
| Export | Formula-injection-safe CSV; no attachment bytes, storage keys or user ids | `test_export` |
| Search | LIKE patterns are bound and escaped | `test_search` |
| Secrets | `secret.key` created atomically with mode 0600; `.env`, `data/`, `*.db` git-ignored | `test_review_regressions` |
| Data | Foreign keys on; cross-table rules in services; `vigil check` re-verifies them | `test_cli`, `test_schema_integrity` |
| Audit | Append-only log keeps the username after account deletion | `test_hardening` |
| Dependencies | `npm audit --omit=dev` and `pip-audit` run in CI | `.github/workflows/ci.yml` |

## Known limits

* One process: the login limiter is in memory (the lockout counter is in the database).
* Personal mode has no authentication: see above.
* No member-management UI: a project has only its creator until one exists.
* Exports are built in memory.
* **Credentials are stored in plain text** (`credentials.secret`), like the rest of the database. The UI
  masks them until *Show* is pressed, they never go into the activity log, are not searchable by secret
  and are excluded from exports and the PDF report. Encrypting them would put the key next to the data
  (see ADR-0008); protect the database file and its backups instead.
* VIGIL never executes commands: the library and the knowledge base only display and copy text.
* Backups contain plaintext data: encrypt them yourself.
* Not designed for exposure to a network or for several real users.

## Checklist before an engagement

- [ ] `vigil check` is clean and you have a recent backup.
- [ ] Disk encryption is on for the machine holding `data/`.
- [ ] The app listens on 127.0.0.1 only.
- [ ] The scope targets match the signed authorisation.
