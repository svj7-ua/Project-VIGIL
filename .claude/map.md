# Map

Stack: FastAPI + SQLAlchemy 2 + Alembic (SQLite) / React 18 + Vite + TS + Tailwind v4 + react-query + react-hook-form/zod + i18next (es-ES, en). Migration head: 0006.

## backend/app
- main.py — create_app(); registers all routers under /api, mounts SPA last
- cli.py — `vigil` CLI: check, backup, restore
- core/ — config (VIGIL_* settings), database (Base, UTCDateTime, get_db), deps, security, middleware, limits, ratelimit, errors (error codes), spa, storage (file lifecycle tied to commit), uploads (MIME allowlist, sha256)
- shared/ — models (UUID/Timestamp mixins, enum_column), enums, pagination (Page[T]), validators, csv_safe, persistence
- modules/auth — User, UserSession, login/setup (personal mode: auth disabled by default)
- modules/projects — Project, ProjectMember; deps ProjectReader/ProjectEditor (project scoping — every router must use them)
- modules/targets — scope targets
- modules/hosts — Host, Tag, host_tags
- modules/ports — Port, PortObservation (history), Service (1:1 with port; cves JSON)
- modules/vulnerabilities — Vulnerability (host, optional port)
- modules/findings — Finding, FindingAsset, finding_vulnerabilities, Attachment
- modules/evidence — text/file evidence for findings and vulns
- modules/notes — Note (one FK target: host/port/service/vuln/finding)
- modules/activity — system change log (activity_events), service.record(); read-only GET /projects/{id}/activity
- modules/audit — AuditLog
- modules/imports — Nmap XML parser + preview/apply
- modules/dashboard, search, export (JSON incl. flags / CSV), report (PDF + walkthrough.py: GET /projects/{id}/walkthrough, SECTIONS map), system (/health)
- modules/journal — JournalEntry (+attachments), links.resolve, filters/timeline; /projects/{id}/journal
- modules/commands — SavedCommand (placeholders, never executed); /projects/{id}/commands
- modules/credentials — Credential (plain text by design); /projects/{id}/credentials
- modules/flags — CtfFlag (kind, value, location, method, host/journal links); /projects/{id}/flags
- migrations/versions — 0001 initial, 0002 audit username, 0003 status_before_archive, 0004 service_cves, 0005 journal/commands/credentials, 0006 CTF fields + ctf_flags + journal in_report

## backend/tests
- test_journal.py (journal, commands, credentials), test_ctf_walkthrough.py (CTF fields, flags, walkthrough, DbSession scope) + ~25 pytest files (test_notes_activity, test_import_nmap*, test_report_pdf, test_archived_projects, test_service_cves, test_schema_integrity, ...)

## frontend/src
- main.tsx — bootstrap (i18n, appearance, QueryClient)
- app/App.tsx — auth gate + route table + IMPLEMENTED map (missing nav entry = Placeholder)
- app/navigation.ts — NAV_ITEMS (sidebar)
- app/Layout.tsx — shell, sidebar, top bar
- lib/ — api.ts (api/send/upload/qs, ApiError), errors.ts, hooks.ts, types.ts, api-types.ts (generated), format.ts, permissions.ts (canEditProject), appearance.ts
- features/ — ctf (FlagsPage/FlagForm, WalkthroughPage: WalkthroughDocument, Terminal, sectionOf, flagRedactor; Ctf.test.tsx), journal (JournalPage/Form[paste/drop screenshots, nameScreenshot]/Panel/EntryCard), commands (CommandsPage/Form/Card/SavedCommandsPanel), credentials (Page/Form/Table/Panel), knowledge (ToolsPage, ToolView), projects, hosts (+NmapImportDialog, nmapCommands.ts), ports (HostDetailPage, PortDetailPage, PortsTable, PortHistory), vulnerabilities, findings, activity (read-only), dashboard, search, settings, auth
- components/help — HelpContext/Button/Drawer (closed by default); components/CopyButton
- knowledge/ — bundled KB: types, topics, context.ts (suggest), tools/*.ts (10 tools), index (findTool)
- lib/ also: clipboard, placeholders, useLocalized, datetime
- components/ — Markdown, NotesPanel, EvidencePanel, ReferenceList, HostPortSelect, GlobalSearch, RequireProject, ArchivedBanner, charts/BarList
- components/ui/ — Button, Alert, Modal/ConfirmDialog, DataTable/Pagination, States, Badge/EnumBadge, Field/Input/Select/Textarea/Checkbox, AsyncSelect
- i18n/ — index.ts, locales/{es-ES,en}/*.json (23 namespaces incl. ctf; parity enforced by i18n.test.ts)
- styles/index.css — tokens, appearance modes, .wt-* walkthrough paper styles and @media print rules

## other
- README.md — portfolio overview: features, screenshots, build steps, AI agent workflow (images from docs/guide/img)
- docs/ — ARCHITECTURE, USAGE, SECURITY, OPERATIONS, INSTALL, DESPLIEGUE, adr/0001..0009
- docs/guide/ — guide.html + img/ (source) and VIGIL-User-Guide.pdf (illustrated user guide)
- scripts/ — VIGIL.bat, vigil.ps1 (Windows launcher)
- e2e/ — Playwright (its chromium is also used to render the guide PDF)
- .github/workflows/ci.yml — CI
