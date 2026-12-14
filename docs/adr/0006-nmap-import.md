# ADR-0006: Nmap import (XML, preview then apply)

**Status:** accepted · 2026-12-15

## Context
Recording hosts, ports and services by hand is slow when the scan results already exist. VIGIL must not
run scanners; reading a file the user provides is data entry.

## Decision
* Import Nmap XML (`-oX`) only; one file may hold many IPs. Not `-oN`/`-oG` (unstructured / lossy).
* Two requests over the same file (`preview`, `apply`) instead of server-side temporary state.
* Merge without overwriting manual data; every imported port adds a history observation (`import`).
* `defusedxml` as a direct dependency; hard limits on size, hosts and ports.
* Scope check is only a warning: the assessor decides.

## Consequences
NSE script output, traceroute and MAC data are not kept (candidates for later). Repeated imports are
safe: they add observations, never duplicates.
