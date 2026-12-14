"""``vigil check`` / ``backup`` / ``restore`` on a real database with real attachments."""

from __future__ import annotations

import json
import zipfile
from pathlib import Path

import pytest
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.cli import DB_NAME, MANIFEST, main, run_backup, run_check, run_restore
from app.core.config import Settings
from tests.conftest import Api
from tests.helpers import make_host, make_port, setup_project
from tests.test_evidence import PNG, upload
from tests.test_findings import finding
from tests.test_vulnerabilities import vuln


@pytest.fixture
def seeded(authed: Api, settings: Settings, db: Session) -> dict:
    """A project with a vulnerability, a finding and a file attachment, on disk."""
    settings.database_url = f"sqlite:///{(settings.data_dir / 'test.db').as_posix()}"
    pid, hid, port = setup_project(authed)
    v = vuln(authed, pid, hid, port_id=port)
    f = finding(authed, pid)
    r = upload(authed, f"/api/projects/{pid}/findings/{f['id']}/evidence/file", "shot.png", PNG)
    assert r.status_code == 201, r.text
    files = [p for p in (settings.attachments_dir).rglob("*") if p.is_file()]
    assert len(files) == 1
    return {"pid": pid, "hid": hid, "port": port, "vuln": v, "finding": f, "file": files[0]}


def codes(issues) -> list[str]:
    return sorted(i.code for i in issues)


def test_clean_data_has_no_problems(seeded, settings: Settings) -> None:
    assert run_check(settings, verify_hashes=True) == []


def test_orphan_missing_and_tampered_files(seeded, settings: Settings, capsys) -> None:
    stray = settings.attachments_dir / "stray.bin"
    stray.write_bytes(b"nothing refers to me")
    assert codes(run_check(settings)) == ["attachment.orphan_file"]

    # Same size, different bytes: only the hash check can notice.
    original = seeded["file"].read_bytes()
    seeded["file"].write_bytes(b"X" * len(original))
    assert "attachment.hash_mismatch" not in codes(run_check(settings))
    assert "attachment.hash_mismatch" in codes(run_check(settings, verify_hashes=True))
    seeded["file"].write_bytes(original + b"extra")
    assert "attachment.size_mismatch" in codes(run_check(settings))

    seeded["file"].unlink()
    assert "attachment.file_missing" in codes(run_check(settings))

    issues = run_check(settings, fix_orphans=True)  # only orphans are ever deleted
    assert not stray.exists() and "attachment.orphan_file" not in codes(issues)
    assert "removed 1 orphan file(s)" in capsys.readouterr().out


def test_cross_table_rules_the_database_cannot_enforce(
    seeded, settings: Settings, authed: Api, db: Session
) -> None:
    other_host = make_host(authed, seeded["pid"], "db-01", "10.0.0.2")
    other_port = make_port(authed, seeded["pid"], other_host, 5432)
    db.execute(
        text("UPDATE vulnerabilities SET port_id = :p WHERE id = :v"),
        {"p": other_port.replace("-", ""), "v": seeded["vuln"]["id"].replace("-", "")},
    )
    db.commit()
    assert "vulnerability.port_not_on_host" in codes(run_check(settings))


def test_foreign_key_and_integrity_problems_are_reported(
    seeded, settings: Settings, db: Session
) -> None:
    db.execute(text("PRAGMA foreign_keys = OFF"))
    db.execute(text("DELETE FROM projects"))
    db.commit()
    assert "database.foreign_key" in codes(run_check(settings))


def test_backup_and_restore_round_trip(seeded, settings: Settings, tmp_path: Path) -> None:
    (settings.data_dir / "secret.key").write_text("never export me")
    archive = run_backup(settings, tmp_path)
    with zipfile.ZipFile(archive) as z:
        names = z.namelist()
        assert DB_NAME in names and MANIFEST in names
        assert not any("secret" in n for n in names)
        assert any(n.startswith("attachments/") for n in names)
        assert json.loads(z.read(MANIFEST))["attachments"] == 1

    fresh = Settings(  # type: ignore[call-arg]
        environment="test", data_dir=tmp_path / "restored", _env_file=None
    )
    assert run_restore(fresh, archive) == []  # restored and re-verified (hashes included)
    restored = [p for p in fresh.attachments_dir.rglob("*") if p.is_file()]
    assert [p.read_bytes() for p in restored] == [seeded["file"].read_bytes()]

    with pytest.raises(Exception, match="is not empty"):
        run_restore(fresh, archive)  # never overwrites
    with pytest.raises(Exception, match="refusing to overwrite"):
        run_backup(settings, archive)


def test_restore_rejects_foreign_and_hostile_archives(tmp_path: Path) -> None:
    from app.cli import CliError

    fresh = Settings(environment="test", data_dir=tmp_path / "d", _env_file=None)  # type: ignore[call-arg]
    junk = tmp_path / "junk.zip"
    junk.write_bytes(b"not a zip")
    with pytest.raises(CliError, match="not a valid zip"):
        run_restore(fresh, junk)

    plain = tmp_path / "plain.zip"
    with zipfile.ZipFile(plain, "w") as z:
        z.writestr("hello.txt", "hi")
    with pytest.raises(CliError, match="not a VIGIL backup"):
        run_restore(fresh, plain)

    evil = tmp_path / "evil.zip"
    with zipfile.ZipFile(evil, "w") as z:
        z.writestr(DB_NAME, "x")
        z.writestr(MANIFEST, "{}")
        z.writestr("attachments/../../escaped.txt", "pwned")
    with pytest.raises(CliError, match="unsafe or unexpected"):
        run_restore(fresh, evil)
    assert not (tmp_path / "escaped.txt").exists()


def test_command_line_exit_codes(seeded, settings: Settings, tmp_path: Path, capsys) -> None:
    assert main(["check"], settings) == 0
    assert "OK" in capsys.readouterr().out
    (settings.attachments_dir / "stray.bin").write_bytes(b"x")
    assert main(["check"], settings) == 1
    assert "attachment.orphan_file" in capsys.readouterr().out
    assert main(["backup", str(tmp_path)], settings) == 0
    assert "sensitive" in capsys.readouterr().out
    missing = Settings(environment="test", data_dir=tmp_path / "empty", _env_file=None)  # type: ignore[call-arg]
    assert main(["check"], missing) == 2
    assert "error:" in capsys.readouterr().err


def _zip(path: Path, entries: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w") as z:
        for name, data in entries.items():
            z.writestr(name, data)
    return path


@pytest.mark.parametrize(
    "name",
    [
        "attachments/../secret.key",
        "attachments/..\\evil.txt",
        "attachments/a/../../x",
        "attachments//x",
        "attachments/C:/x",
        "../evil",
        "/abs",
        "other/file",
    ],
)
def test_restore_refuses_every_path_trick_and_leaves_nothing(name: str, tmp_path: Path) -> None:
    from app.cli import CliError

    target = tmp_path / "d"
    fresh = Settings(environment="test", data_dir=target, _env_file=None)  # type: ignore[call-arg]
    archive = _zip(tmp_path / "a.zip", {DB_NAME: b"x", MANIFEST: b"{}", name: b"pwned"})
    with pytest.raises(CliError):
        run_restore(fresh, archive)
    assert not target.exists() and list(tmp_path.glob("*.key")) == []


def test_restore_needs_a_really_empty_directory_and_undoes_a_bad_database(
    tmp_path: Path,
) -> None:
    from app.cli import CliError

    target = tmp_path / "d"
    target.mkdir()
    (target / "secret.key").write_text("keep me")
    fresh = Settings(environment="test", data_dir=target, _env_file=None)  # type: ignore[call-arg]
    archive = _zip(tmp_path / "a.zip", {DB_NAME: b"not sqlite", MANIFEST: b"{}"})
    with pytest.raises(CliError, match="not empty"):
        run_restore(fresh, archive)
    assert (target / "secret.key").read_text() == "keep me"

    (target / "secret.key").unlink()
    with pytest.raises(CliError, match="could not restore"):  # a bad DB: error, not a traceback
        run_restore(fresh, archive)
    assert list(target.iterdir()) == []  # and nothing half-restored is left


def test_backup_into_a_folder_that_does_not_exist_yet(seeded, settings: Settings, tmp_path) -> None:
    out = run_backup(settings, tmp_path / "Backups")
    assert out.parent.name == "Backups" and out.suffix == ".zip"
