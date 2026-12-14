# ADR-0003: The API returns error codes, not messages

**Status:** accepted · 2026-12-14

## Decision
Every error response is `{"error": {"code": "<namespace.reason>", "params": {...}}}`.
Unhandled exceptions return `error.internal` and are only logged server-side.
The frontend translates codes through the `errors` i18n namespace.

## Rationale
The UI must switch between Spanish (Spain) and English. Keeping all user-facing text in the
frontend avoids duplicating translations and leaking internal details.

## Consequences
Every new error code needs an entry in both `errors.json` files (a test checks key parity).
