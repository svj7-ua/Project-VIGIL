"""Local maintenance commands: ``vigil check``, ``vigil backup`` and ``vigil restore``.

They work on the data directory only (SQLite database + attachments) and never touch the network.
Exit codes: 0 = fine, 1 = problems found, 2 = the command could not run (bad arguments, restore
refused...).
"""

from __future__ import annotations

import argparse
import contextlib
import hashlib
import json
import sqlite3
import sys
import uuid
import zipfile
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from sqlalchemy import text
from sqlalchemy.engine import Engine, make_url
from sqlalchemy.exc import SQLAlchemyError

from app import __version__
from app.core.config import Settings, get_settings
from app.core.database import build_engine

DB_NAME = "vigil.db"
MANIFEST = "manifest.json"
ATTACHMENTS = "attachments"


class CliError(Exception):
    """A problem to report to the user (exit code 2)."""


@dataclass(frozen=True)
class Issue:
    code: str
    detail: str

    def __str__(self) -> str:
        return f"[{self.code}] {self.detail}"


# --- integrity check -------------------------------------------------------------------------

# Rules that span tables and that the database itself does not enforce (see ARCHITECTURE.md).
# Each query returns the ids of the offending rows.
CONSISTENCY_RULES: dict[str, str] = {
    "vulnerability.port_not_on_host": """
        SELECT v.id FROM vulnerabilities v JOIN ports p ON p.id = v.port_id
        WHERE p.host_id <> v.host_id""",
    "vulnerability.host_other_project": """
        SELECT v.id FROM vulnerabilities v JOIN hosts h ON h.id = v.host_id
        WHERE h.project_id <> v.project_id""",
    "host.target_other_project": """
        SELECT h.id FROM hosts h JOIN targets t ON t.id = h.target_id
        WHERE t.project_id <> h.project_id""",
    "host.parent_other_project": """
        SELECT h.id FROM hosts h JOIN hosts p ON p.id = h.parent_host_id
        WHERE p.project_id <> h.project_id""",
    "finding_asset.host_other_project": """
        SELECT a.id FROM finding_assets a
        JOIN findings f ON f.id = a.finding_id JOIN hosts h ON h.id = a.host_id
        WHERE h.project_id <> f.project_id""",
    "finding_asset.port_not_on_host": """
        SELECT a.id FROM finding_assets a JOIN ports p ON p.id = a.port_id
        WHERE p.host_id <> a.host_id""",
    "finding_vulnerability.other_project": """
        SELECT fv.finding_id FROM finding_vulnerabilities fv
        JOIN findings f ON f.id = fv.finding_id
        JOIN vulnerabilities v ON v.id = fv.vulnerability_id
        WHERE v.project_id <> f.project_id""",
    "evidence.parent_other_project": """
        SELECT e.id FROM evidence e
        LEFT JOIN findings f ON f.id = e.finding_id
        LEFT JOIN vulnerabilities v ON v.id = e.vulnerability_id
        WHERE (f.id IS NOT NULL AND f.project_id <> e.project_id)
           OR (v.id IS NOT NULL AND v.project_id <> e.project_id)""",
    "evidence.attachment_other_project": """
        SELECT e.id FROM evidence e JOIN attachments a ON a.id = e.attachment_id
        WHERE a.project_id <> e.project_id""",
    "note.target_other_project": """
        SELECT n.id FROM notes n
        LEFT JOIN hosts h ON h.id = n.host_id
        LEFT JOIN ports po ON po.id = n.port_id LEFT JOIN hosts ph ON ph.id = po.host_id
        LEFT JOIN services s ON s.id = n.service_id
        LEFT JOIN ports sp ON sp.id = s.port_id LEFT JOIN hosts sh ON sh.id = sp.host_id
        LEFT JOIN vulnerabilities v ON v.id = n.vulnerability_id
        LEFT JOIN findings f ON f.id = n.finding_id
        WHERE (h.id IS NOT NULL AND h.project_id <> n.project_id)
           OR (ph.id IS NOT NULL AND ph.project_id <> n.project_id)
           OR (sh.id IS NOT NULL AND sh.project_id <> n.project_id)
           OR (v.id IS NOT NULL AND v.project_id <> n.project_id)
           OR (f.id IS NOT NULL AND f.project_id <> n.project_id)""",
}


def _attachments_root(settings: Settings) -> Path:
    return settings.attachments_dir


def _database_check(engine: Engine) -> list[Issue]:
    issues: list[Issue] = []
    with engine.connect() as conn:
        for (row,) in conn.execute(text("PRAGMA integrity_check")):
            if row != "ok":
                issues.append(Issue("database.integrity", str(row)))
        for table, rowid, parent, _fk in conn.execute(text("PRAGMA foreign_key_check")):
            issues.append(
                Issue("database.foreign_key", f"{table} row {rowid} points to a missing {parent}")
            )
    return issues


def _consistency_check(engine: Engine) -> list[Issue]:
    issues: list[Issue] = []
    with engine.connect() as conn:
        for code, sql in CONSISTENCY_RULES.items():
            for (row_id,) in conn.execute(text(sql)):
                issues.append(Issue(code, f"id {_uuid(row_id)}"))
    return issues


def _file_check(
    engine: Engine, root: Path, *, verify_hashes: bool
) -> tuple[list[Issue], list[Path]]:
    """Attachments without a file, files without an attachment, and (optionally) bad hashes."""
    issues: list[Issue] = []
    with engine.connect() as conn:
        rows = conn.execute(
            text("SELECT id, project_id, storage_key, sha256, size_bytes FROM attachments")
        ).all()
    known: set[Path] = set()
    for att_id, project_id, key, sha256, size in rows:
        att_id = _uuid(att_id)
        path = _find_file(root, _uuid(project_id), key)
        if path is None:
            issues.append(Issue("attachment.file_missing", f"attachment {att_id} ({key})"))
            continue
        known.add(path.resolve())
        if path.stat().st_size != size:
            issues.append(Issue("attachment.size_mismatch", f"attachment {att_id} ({key})"))
        elif verify_hashes and _sha256(path) != sha256:
            issues.append(Issue("attachment.hash_mismatch", f"attachment {att_id} ({key})"))
    orphans = (
        sorted(p for p in root.rglob("*") if p.is_file() and p.resolve() not in known)
        if root.exists()
        else []
    )
    for orphan in orphans:
        issues.append(Issue("attachment.orphan_file", str(orphan.relative_to(root))))
    return issues, orphans


def _uuid(value: object) -> uuid.UUID:
    """SQLite hands UUIDs back as 32 hex characters; the files live under the dashed form."""
    return value if isinstance(value, uuid.UUID) else uuid.UUID(str(value))


def _find_file(root: Path, project_id: uuid.UUID, key: str) -> Path | None:
    candidate = root / str(project_id) / key
    return candidate if candidate.is_file() else None


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        while chunk := handle.read(1024 * 1024):
            digest.update(chunk)
    return digest.hexdigest()


def run_check(
    settings: Settings, *, verify_hashes: bool = False, fix_orphans: bool = False
) -> list[Issue]:
    _require_sqlite(settings)
    db_path = _db_path(settings)
    if not db_path.is_file():
        raise CliError(f"no database at {db_path}")
    engine = build_engine(settings.resolved_database_url)
    try:
        issues = _database_check(engine) + _consistency_check(engine)
        file_issues, orphans = _file_check(
            engine, _attachments_root(settings), verify_hashes=verify_hashes
        )
        issues += file_issues
    finally:
        engine.dispose()
    if fix_orphans:
        removed = 0
        for orphan in orphans:
            orphan.unlink(missing_ok=True)
            removed += 1
        issues = [i for i in issues if i.code != "attachment.orphan_file"]
        print(f"removed {removed} orphan file(s)")
    return issues


# --- backup / restore ------------------------------------------------------------------------


def _require_sqlite(settings: Settings) -> None:
    if not settings.resolved_database_url.startswith("sqlite"):
        raise CliError("only SQLite databases are supported by this command")


def _db_path(settings: Settings) -> Path:
    database = make_url(settings.resolved_database_url).database
    return Path(database) if database else settings.data_dir / DB_NAME


def run_backup(settings: Settings, destination: Path) -> Path:
    """One ``.zip`` with a consistent copy of the database and the attachments.

    The secret key is deliberately not included: sessions are not worth restoring and the key
    must not travel with the data. The archive itself contains sensitive assessment data.
    """
    _require_sqlite(settings)
    db_path = _db_path(settings)
    if not db_path.is_file():
        raise CliError(f"no database at {db_path}")
    target = destination
    if not target.suffix and not target.exists():
        target.mkdir(parents=True)  # "C:\\Backups\\" that does not exist yet: it is a folder
    if target.is_dir():
        target = target / f"vigil-backup-{datetime.now(UTC):%Y%m%d-%H%M%S}.zip"
    if target.exists():
        raise CliError(f"{target} already exists; refusing to overwrite it")
    target.parent.mkdir(parents=True, exist_ok=True)

    snapshot = target.with_suffix(".snapshot.tmp")
    source = sqlite3.connect(db_path)
    copy = sqlite3.connect(snapshot)
    try:
        source.backup(copy)  # consistent even while the app is running
    finally:
        copy.close()
        source.close()
    try:
        with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
            archive.write(snapshot, DB_NAME)
            files = 0
            root = _attachments_root(settings)
            if root.exists():
                for path in sorted(p for p in root.rglob("*") if p.is_file()):
                    archive.write(path, f"{ATTACHMENTS}/{path.relative_to(root).as_posix()}")
                    files += 1
            manifest = {
                "vigil_version": __version__,
                "created_at": datetime.now(UTC).isoformat(),
                "attachments": files,
            }
            archive.writestr(MANIFEST, json.dumps(manifest, indent=2))
    except BaseException:
        target.unlink(missing_ok=True)
        raise
    finally:
        snapshot.unlink(missing_ok=True)
    return target


def run_restore(settings: Settings, archive_path: Path) -> list[Issue]:
    """Unpack a backup into an EMPTY data directory (it never overwrites anything).

    Every entry name is validated before anything is written, files are created with exclusive
    mode, and whatever was written is removed again if the restore fails half way.
    """
    _require_sqlite(settings)
    if not archive_path.is_file():
        raise CliError(f"{archive_path} does not exist")
    data_dir = settings.data_dir
    if data_dir.exists() and any(data_dir.iterdir()):
        raise CliError(
            f"{data_dir} is not empty; restore only into an empty data directory "
            "(move the current one away first)"
        )
    db_path = _db_path(settings)
    root = _attachments_root(settings)
    created_dir = not data_dir.exists()
    written: list[Path] = []
    try:
        with zipfile.ZipFile(archive_path) as archive:
            names = archive.namelist()
            plan = _plan_restore(names, db_path, root)
            data_dir.mkdir(parents=True, exist_ok=True)
            for name, destination in plan:
                destination.parent.mkdir(parents=True, exist_ok=True)
                with archive.open(name) as source, destination.open("xb") as out:
                    written.append(destination)
                    while chunk := source.read(1024 * 1024):
                        out.write(chunk)
        root.mkdir(parents=True, exist_ok=True)
        return run_check(settings, verify_hashes=True)
    except zipfile.BadZipFile as exc:
        _undo(written, data_dir, created_dir)
        raise CliError(f"{archive_path} is not a valid zip file") from exc
    except (CliError, OSError, sqlite3.Error, SQLAlchemyError, KeyError) as exc:
        _undo(written, data_dir, created_dir)
        if isinstance(exc, CliError):
            raise
        raise CliError(f"could not restore {archive_path.name}: {exc}") from exc


def _plan_restore(names: list[str], db_path: Path, root: Path) -> list[tuple[str, Path]]:
    """Map archive entries to destinations, refusing anything unexpected or unsafe."""
    if DB_NAME not in names or MANIFEST not in names:
        raise CliError("not a VIGIL backup (database or manifest missing)")
    if len(set(names)) != len(names):
        raise CliError("the backup lists the same entry twice")
    plan: list[tuple[str, Path]] = []
    resolved_root = root.resolve()
    for name in names:
        if name == MANIFEST:
            continue
        if name == DB_NAME:
            plan.append((name, db_path))
            continue
        parts = name.split("/")
        unsafe = (
            "\\" in name
            or ":" in name
            or name.startswith("/")
            or any(part in ("", ".", "..") for part in parts[1:])
            or any(ord(ch) < 32 for ch in name)
        )
        if parts[0] != ATTACHMENTS or len(parts) < 2 or unsafe:
            if name.endswith("/") and parts[0] == ATTACHMENTS and not unsafe:
                continue  # an explicit directory entry
            raise CliError(f"unsafe or unexpected entry in the backup: {name!r}")
        destination = (root.joinpath(*parts[1:])).resolve()
        if not destination.is_relative_to(resolved_root):
            raise CliError(f"unsafe path in the backup: {name!r}")
        plan.append((name, destination))
    return plan


def _undo(written: list[Path], data_dir: Path, created_dir: bool) -> None:
    for path in written:
        path.unlink(missing_ok=True)
    for sub in sorted((p for p in data_dir.rglob("*") if p.is_dir()), reverse=True):
        with contextlib.suppress(OSError):
            sub.rmdir()
    if created_dir:
        with contextlib.suppress(OSError):
            data_dir.rmdir()


# --- entry point -----------------------------------------------------------------------------


def _build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="vigil", description="VIGIL maintenance commands")
    parser.add_argument("--version", action="version", version=f"vigil {__version__}")
    sub = parser.add_subparsers(dest="command", required=True)

    check = sub.add_parser("check", help="verify the integrity of the database and the files")
    check.add_argument("--verify-hashes", action="store_true", help="re-hash every attachment")
    check.add_argument("--fix-orphans", action="store_true", help="delete files nothing refers to")

    backup = sub.add_parser("backup", help="write a .zip with the database and the attachments")
    backup.add_argument("destination", type=Path, help="a .zip path or an existing directory")

    restore = sub.add_parser("restore", help="restore a backup into an empty data directory")
    restore.add_argument("archive", type=Path)
    return parser


def _report(issues: list[Issue]) -> int:
    if not issues:
        print("OK: no problems found")
        return 0
    for issue in issues:
        print(issue)
    print(f"{len(issues)} problem(s) found")
    return 1


def main(argv: list[str] | None = None, settings: Settings | None = None) -> int:
    args = _build_parser().parse_args(argv)
    settings = settings or get_settings()
    try:
        if args.command == "check":
            return _report(
                run_check(settings, verify_hashes=args.verify_hashes, fix_orphans=args.fix_orphans)
            )
        if args.command == "backup":
            written = run_backup(settings, args.destination)
            print(f"backup written to {written}")
            print("It contains sensitive assessment data: store it somewhere safe.")
            return 0
        issues = run_restore(settings, args.archive)
        print(f"restored into {settings.data_dir}")
        return _report(issues)
    except CliError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
