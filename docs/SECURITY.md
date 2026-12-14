# Security / Seguridad

VIGIL stores sensitive assessment data. It is a **local, single-user** tool: bind it to `127.0.0.1`.
Report problems privately to the maintainer; do not open a public issue with exploit details.

## Controls and how they are checked

| Area | Control | Verified by |
|---|---|---|
| Network | Listens on 127.0.0.1; `Host` allow-list (anti DNS-rebinding) | `test_smoke`, `test_review_regressions`, E2E `security.spec` |
| Passwords | Argon2; 12+ characters; login rate limit and account lockout | `test_auth`, `test_review_regressions` |
| Sessions | Opaque random token, only its SHA-256 stored; HttpOnly + SameSite=Strict cookie; idle and absolute expiry; revoked on password change/logout | `test_auth`, E2E |
| CSRF | Double-submit token on every unsafe method; cross-site POST guard | `test_auth`, `test_review_regressions`, E2E |
| Headers | Strict CSP (`script-src 'self'`, `style-src 'self'`, no inline), `nosniff`, `frame-ancestors 'none'`, no referrer | `test_auth`, `test_review_regressions`, E2E |
| Authorisation | Every project route resolves the caller's role; non-members get 404 | per-module tests, `test_hardening` |
| Uploads | Extension allow-list **and** magic bytes must agree; whole-file UTF-8/NUL check for text; size counted by middleware (also chunked); random storage name; SHA-256 | `test_evidence`, `test_hardening` |
| Downloads | `attachment` by default; inline only for verified raster images; `CSP: default-src 'none'; sandbox` on file responses | `test_evidence` |
| Content | Markdown without raw HTML; references reject `javascript:`/`data:`/`file:`; no `dangerouslySetInnerHTML` | frontend tests, E2E |
| Export | Formula-injection-safe CSV; no attachment bytes, storage keys or user ids | `test_export` |
| Search | LIKE patterns are bound and escaped | `test_search` |
| Secrets | `secret.key` created atomically with mode 0600; `.env`, `data/`, `*.db` git-ignored | `test_review_regressions` |
| Data | Foreign keys on; cross-table rules in services; `vigil check` re-verifies them | `test_cli`, `test_schema_integrity` |
| Audit | Append-only log keeps the username after account deletion | `test_hardening` |
| Dependencies | `npm audit --omit=dev` and `pip-audit` run in CI | `.github/workflows/ci.yml` |

## Known limits

* One process: the login limiter is in memory (the lockout counter is in the database).
* No member-management UI: a project has only its creator until one exists.
* Exports are built in memory.
* Backups contain plaintext data: encrypt them yourself.
* Not designed for exposure to a network or for several real users.

## Checklist before an engagement

- [ ] `vigil check` is clean and you have a recent backup.
- [ ] Disk encryption is on for the machine holding `data/`.
- [ ] The app listens on 127.0.0.1 only.
- [ ] The scope targets match the signed authorisation.
