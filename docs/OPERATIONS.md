# Operations / Operación

Maintenance commands live in the `vigil` program installed with the backend (local only, no network).
Run them from `backend/` with the virtual environment, e.g. `.\.venv\Scripts\vigil check`.
Use `VIGIL_DATA_DIR` to point them at another data directory.

| Command | Exit code |
|---|---|
| `vigil check` | `0` fine · `1` problems found · `2` could not run |
| `vigil backup <file.zip or folder>` | `0` · `2` |
| `vigil restore <file.zip>` | `0` · `1` (restored but `check` found problems) · `2` (refused) |

## Check / Comprobar

```powershell
.\.venv\Scripts\vigil check                 # fast
.\.venv\Scripts\vigil check --verify-hashes # also re-hashes every attachment (slower)
.\.venv\Scripts\vigil check --fix-orphans   # deletes files nothing refers to
```

It reports: SQLite integrity and foreign-key errors; rules the database cannot enforce (a vulnerability's
port belongs to its host; hosts, assets, evidence and notes stay in their project); attachments whose
file is missing, has a different size or hash; files in `attachments/` that no attachment refers to.
`--fix-orphans` only ever deletes those last files. Stop the app (or make sure nobody is uploading)
before using it: a file being uploaded right now looks like an orphan.

## Backup / Copia de seguridad

```powershell
.\.venv\Scripts\vigil backup C:\Backups\
```

Writes one `.zip` with a consistent snapshot of the database and all attachments (the database is
copied first, then the files: avoid uploading or deleting evidence while it runs, or `check` may report
a missing file on restore). If the destination is a folder that does not exist yet, it is created.
 **It does not include `secret.key`** (sessions are not worth restoring) and **it contains
sensitive assessment data**: keep it encrypted and delete old copies. It never overwrites an existing file.

## Restore / Restaurar

```powershell
# 1. stop the app; 2. move the current data directory away; 3.
.\.venv\Scripts\vigil restore C:\Backups\vigil-backup-20260101-120000.zip
```

It only restores into a **completely empty** (or missing) data directory and refuses otherwise. It
validates every entry name before writing anything (no `..`, backslashes, drive letters or unexpected
folders), creates files exclusively, removes what it wrote if anything fails, and runs
`check --verify-hashes` at the end. You will have to sign in again; a new `secret.key` is generated on
the next start. A backup from an older version needs `alembic upgrade head` afterwards.

## Rotating the secret key / Rotar la clave

Delete `data/secret.key` and restart: every session is invalidated. Passwords are unaffected
(Argon2 hashes).
