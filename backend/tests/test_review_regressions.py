"""Regression tests for issues found in the Phase 1 review."""

from __future__ import annotations

import os
from datetime import date
from pathlib import Path

import pytest
from alembic import command
from alembic.autogenerate import compare_metadata
from alembic.config import Config
from alembic.migration import MigrationContext
from fastapi import FastAPI
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy import select
from sqlalchemy.dialects import postgresql
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session
from sqlalchemy.schema import CreateIndex, CreateTable

from app.core.config import Settings
from app.core.database import Base
from app.core.middleware import SecurityHeadersMiddleware
from app.core.security import (
    MAX_PASSWORD_LENGTH,
    PasswordPolicyError,
    hash_password,
    verify_password,
)
from app.main import create_app
from app.models import (
    Attachment,
    Evidence,
    Finding,
    FindingAsset,
    Host,
    Port,
    PortObservation,
    Project,
    Tag,
    User,
    Vulnerability,
)
from app.shared.enums import (
    EvidenceKind,
    FindingStatus,
    PortProtocol,
    PortState,
    Severity,
)

BACKEND_DIR = Path(__file__).resolve().parents[1]


def _project(db: Session) -> Project:
    p = Project(name="Demo", start_date=date(2026, 1, 1))
    db.add(p)
    db.flush()
    return p


def _host(db: Session, p: Project) -> Host:
    h = Host(project_id=p.id, name="srv", ip_address="10.0.0.1")
    db.add(h)
    db.flush()
    return h


def _port(db: Session, h: Host, number: int) -> Port:
    port = Port(host_id=h.id, number=number, protocol=PortProtocol.TCP, state=PortState.OPEN)
    db.add(port)
    db.flush()
    return port


def _finding(db: Session, p: Project) -> Finding:
    f = Finding(project_id=p.id, title="f", severity=Severity.HIGH, status=FindingStatus.OPEN)
    db.add(f)
    db.flush()
    return f


# --- schema -------------------------------------------------------------------------------


def test_schema_compiles_for_postgresql() -> None:
    """Every table and index must render valid-looking DDL for PostgreSQL."""
    dialect = postgresql.dialect()
    for table in Base.metadata.sorted_tables:
        ddl = str(CreateTable(table).compile(dialect=dialect))
        assert "CREATE TABLE" in ddl
        for index in table.indexes:
            str(CreateIndex(index).compile(dialect=dialect))
        # boolean + boolean does not exist in PostgreSQL
        assert ") + (" not in ddl.replace("CASE", "").replace("END", "") or "CASE" in ddl


def test_migration_matches_models_and_downgrades(engine, settings: Settings) -> None:
    with engine.connect() as conn:
        diff = compare_metadata(MigrationContext.configure(conn), Base.metadata)
    assert diff == []

    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{(settings.data_dir / 'test.db').as_posix()}")
    engine.dispose()
    command.downgrade(cfg, "base")


def test_finding_can_affect_several_ports_of_one_host(db: Session) -> None:
    p = _project(db)
    h = _host(db, p)
    f = _finding(db, p)
    p80, p443 = _port(db, h, 80), _port(db, h, 443)
    db.add_all(
        [
            FindingAsset(finding_id=f.id, host_id=h.id, port_id=p80.id),
            FindingAsset(finding_id=f.id, host_id=h.id, port_id=p443.id),
            FindingAsset(finding_id=f.id, host_id=h.id),  # the host as a whole
        ]
    )
    db.flush()


def test_finding_asset_duplicates_rejected(db: Session) -> None:
    p = _project(db)
    h = _host(db, p)
    f = _finding(db, p)
    port = _port(db, h, 80)
    db.add(FindingAsset(finding_id=f.id, host_id=h.id, port_id=port.id))
    db.flush()
    db.add(FindingAsset(finding_id=f.id, host_id=h.id, port_id=port.id))
    with pytest.raises(IntegrityError):
        db.flush()
    db.rollback()

    p = _project(db)
    h = _host(db, p)
    f = _finding(db, p)
    db.add(FindingAsset(finding_id=f.id, host_id=h.id))
    db.flush()
    db.add(FindingAsset(finding_id=f.id, host_id=h.id))
    with pytest.raises(IntegrityError):
        db.flush()


def test_deleting_port_removes_its_finding_asset_row(db: Session) -> None:
    p = _project(db)
    h = _host(db, p)
    f = _finding(db, p)
    port = _port(db, h, 80)
    db.add(FindingAsset(finding_id=f.id, host_id=h.id, port_id=port.id))
    db.flush()
    db.delete(port)
    db.flush()
    assert db.scalars(select(FindingAsset)).all() == []  # not widened to "whole host"


def test_port_history_survives_port_deletion(db: Session) -> None:
    p = _project(db)
    h = _host(db, p)
    port = _port(db, h, 22)
    db.add(
        PortObservation(
            port_id=port.id,
            host_id=h.id,
            number=22,
            protocol=PortProtocol.TCP,
            state=PortState.OPEN,
            service_name="ssh",
        )
    )
    db.flush()
    db.delete(port)
    db.flush()
    db.expire_all()
    obs = db.scalars(select(PortObservation)).one()
    assert obs.port_id is None
    assert (obs.number, obs.protocol) == (22, PortProtocol.TCP)


def test_port_history_removed_with_host(db: Session) -> None:
    p = _project(db)
    h = _host(db, p)
    port = _port(db, h, 22)
    db.add(
        PortObservation(
            port_id=port.id,
            host_id=h.id,
            number=22,
            protocol=PortProtocol.TCP,
            state=PortState.OPEN,
        )
    )
    db.flush()
    db.delete(h)
    db.flush()
    assert db.scalars(select(PortObservation)).all() == []


@pytest.mark.parametrize(
    ("kind", "content", "with_attachment"),
    [
        (EvidenceKind.TEXT, "x", True),  # text must not carry an attachment
        (EvidenceKind.IMAGE, "x", True),  # file kinds must not carry text
        (EvidenceKind.IMAGE, None, False),  # file kinds need an attachment
        (EvidenceKind.TEXT, None, False),  # text needs content
    ],
)
def test_evidence_payload_must_match_kind(
    db: Session, kind: EvidenceKind, content: str | None, with_attachment: bool
) -> None:
    p = _project(db)
    f = _finding(db, p)
    attachment_id = None
    if with_attachment:
        a = Attachment(
            project_id=p.id,
            storage_key="k",
            original_filename="a.png",
            mime_type="image/png",
            size_bytes=1,
            sha256="0" * 64,
        )
        db.add(a)
        db.flush()
        attachment_id = a.id
    db.add(
        Evidence(
            project_id=p.id,
            finding_id=f.id,
            kind=kind,
            title="e",
            content=content,
            attachment_id=attachment_id,
        )
    )
    with pytest.raises(IntegrityError):
        db.flush()


@pytest.mark.parametrize(("size", "sha"), [(-1, "0" * 64), (1, "abc")])
def test_attachment_checks(db: Session, size: int, sha: str) -> None:
    p = _project(db)
    db.add(
        Attachment(
            project_id=p.id,
            storage_key="k",
            original_filename="a",
            mime_type="text/plain",
            size_bytes=size,
            sha256=sha,
        )
    )
    with pytest.raises(IntegrityError):
        db.flush()


def test_host_empty_string_address_rejected(db: Session) -> None:
    p = _project(db)
    db.add(Host(project_id=p.id, name="x", ip_address=""))
    with pytest.raises(IntegrityError):
        db.flush()


def test_username_must_be_lowercase(db: Session) -> None:
    db.add(User(username="Admin", password_hash="x"))
    with pytest.raises(IntegrityError):
        db.flush()


def test_tag_names_unique_case_insensitively(db: Session) -> None:
    p = _project(db)
    db.add(Tag(project_id=p.id, name="Web"))
    db.flush()
    db.add(Tag(project_id=p.id, name="web"))
    with pytest.raises(IntegrityError):
        db.flush()


def test_cvss_keeps_one_decimal(db: Session) -> None:
    p = _project(db)
    h = _host(db, p)
    v = Vulnerability(
        project_id=p.id, host_id=h.id, title="v", severity=Severity.HIGH, cvss_score=7.3
    )
    db.add(v)
    db.flush()
    db.expire_all()
    assert db.get(Vulnerability, v.id).cvss_score == 7.3


# --- core / security ----------------------------------------------------------------------


def test_empty_secret_key_means_generate(tmp_path: Path) -> None:
    s = Settings(data_dir=tmp_path, secret_key="", _env_file=None)  # type: ignore[arg-type,call-arg]
    assert s.secret_key is None
    key = s.get_secret_key()
    assert len(key) >= 32
    assert s.get_secret_key() == key  # stable across calls/processes
    if os.name == "posix":
        assert oct((tmp_path / "secret.key").stat().st_mode & 0o777) == "0o600"


def test_short_secret_key_rejected(tmp_path: Path) -> None:
    with pytest.raises(ValidationError):
        Settings(data_dir=tmp_path, secret_key="short", _env_file=None)  # type: ignore[arg-type,call-arg]


def test_truncated_secret_file_fails_loudly(tmp_path: Path) -> None:
    (tmp_path / "secret.key").write_text("", encoding="utf-8")
    s = Settings(data_dir=tmp_path, _env_file=None)  # type: ignore[call-arg]
    with pytest.raises(RuntimeError):
        s.get_secret_key()


def test_password_policy() -> None:
    with pytest.raises(PasswordPolicyError, match="too_short"):
        hash_password("short")
    with pytest.raises(PasswordPolicyError, match="too_long"):
        hash_password("x" * (MAX_PASSWORD_LENGTH + 1))
    h = hash_password("a-long-enough-password")
    assert not verify_password(h, "x" * (MAX_PASSWORD_LENGTH + 1))


def test_foreign_host_header_rejected(client: TestClient) -> None:
    r = client.get("/api/health", headers={"Host": "evil.example"})
    assert r.status_code == 400
    assert client.get("/api/health", headers={"Host": "localhost:8000"}).status_code == 200


def test_error_responses_carry_security_headers(settings: Settings) -> None:
    app: FastAPI = create_app(settings)

    @app.get("/api/boom")
    def boom() -> None:
        raise RuntimeError("secret internal detail")

    with TestClient(app, raise_server_exceptions=False) as c:
        r = c.get("/api/boom")
    assert r.status_code == 500
    assert r.json() == {"error": {"code": "error.internal", "params": {}}}
    assert "secret" not in r.text
    assert r.headers["x-content-type-options"] == "nosniff"
    assert "default-src 'self'" in r.headers["content-security-policy"]
    assert r.headers["cache-control"] == "no-store"
    assert SecurityHeadersMiddleware  # imported for clarity of what is under test


def test_validation_errors_follow_adr_format(client: TestClient) -> None:
    app = client.app

    @app.get("/api/needs-int")  # type: ignore[attr-defined]
    def needs_int(n: int) -> int:
        return n

    r = client.get("/api/needs-int", params={"n": "abc"})
    assert r.status_code == 422
    body = r.json()["error"]
    assert body["code"] == "error.validation"
    assert body["params"]["fields"][0]["loc"] == ["query", "n"]


def test_upgrading_keeps_existing_data(tmp_path: Path) -> None:
    """Migrating a database that already holds projects must not delete anything.

    (A SQLite table rebuild with foreign keys ON cascades; migrations 0003/0004 use plain ALTER.)
    """
    import sqlite3
    import uuid

    db_file = tmp_path / "upgrade.db"
    cfg = Config(str(BACKEND_DIR / "alembic.ini"))
    cfg.set_main_option("script_location", str(BACKEND_DIR / "migrations"))
    cfg.set_main_option("sqlalchemy.url", f"sqlite:///{db_file.as_posix()}")
    command.upgrade(cfg, "0002")

    con = sqlite3.connect(db_file)
    con.execute("PRAGMA foreign_keys=ON")

    def insert(table: str, **given: object) -> None:
        cols = con.execute(f"PRAGMA table_info({table})").fetchall()
        row = dict(given)
        for _, name, ctype, notnull, default, _pk in cols:
            if name in row or not notnull or default is not None:
                continue
            ctype = ctype.upper()
            row[name] = (
                "[]" if "JSON" in ctype else 0 if "INT" in ctype or "BOOL" in ctype
                else "2026-01-01 00:00:00" if "DATE" in ctype or "TIME" in ctype else "x"
            )  # fmt: skip
        columns = ",".join(f'"{c}"' for c in row)
        marks = ",".join("?" * len(row))
        con.execute(f"INSERT INTO {table} ({columns}) VALUES ({marks})", list(row.values()))

    ids = {k: uuid.uuid4().hex for k in ("user", "project", "host", "port", "service")}
    insert("users", id=ids["user"], username="u", locale="es-ES", theme="dark")
    insert("projects", id=ids["project"], name="P", status="planning", start_date="2026-01-01")
    insert("project_members", project_id=ids["project"], user_id=ids["user"], role="owner")
    insert(
        "hosts",
        id=ids["host"],
        project_id=ids["project"],
        name="h",
        ip_address="10.0.0.1",
        status="up",
    )
    insert("ports", id=ids["port"], host_id=ids["host"], number=80, protocol="tcp", state="open")
    insert("services", id=ids["service"], port_id=ids["port"], name="http")
    con.commit()
    con.close()

    command.upgrade(cfg, "head")

    con = sqlite3.connect(db_file)
    for table in ("projects", "project_members", "hosts", "ports", "services"):
        assert con.execute(f"SELECT COUNT(*) FROM {table}").fetchone()[0] == 1, table
    assert con.execute("SELECT status_before_archive FROM projects").fetchone() == (None,)
    assert con.execute("SELECT cves FROM services").fetchone() == ("[]",)
    con.close()
