"""Database-level integrity: constraints must hold even if the service layer is bypassed."""

from __future__ import annotations

from datetime import date

import pytest
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models import (
    Evidence,
    Finding,
    Host,
    Note,
    Port,
    Project,
    Target,
    Vulnerability,
)
from app.shared.enums import (
    EvidenceKind,
    FindingStatus,
    PortProtocol,
    PortState,
    Severity,
    TargetType,
)


def _project(db: Session) -> Project:
    p = Project(name="Demo", start_date=date(2026, 1, 1))
    db.add(p)
    db.flush()
    return p


def _host(db: Session, p: Project, **kw) -> Host:
    h = Host(project_id=p.id, name="srv", ip_address="10.0.0.1", **kw)
    db.add(h)
    db.flush()
    return h


def test_project_end_date_before_start_rejected(db: Session) -> None:
    db.add(Project(name="x", start_date=date(2026, 2, 1), end_date=date(2026, 1, 1)))
    with pytest.raises(IntegrityError):
        db.flush()


def test_target_unique_per_project(db: Session) -> None:
    p = _project(db)
    db.add(Target(project_id=p.id, type=TargetType.IPV4, value="10.0.0.1"))
    db.flush()
    db.add(Target(project_id=p.id, type=TargetType.IPV4, value="10.0.0.1"))
    with pytest.raises(IntegrityError):
        db.flush()


def test_host_requires_address_or_hostname(db: Session) -> None:
    p = _project(db)
    db.add(Host(project_id=p.id, name="ghost"))
    with pytest.raises(IntegrityError):
        db.flush()


def test_port_number_range_and_uniqueness(db: Session) -> None:
    p = _project(db)
    h = _host(db, p)
    db.add(Port(host_id=h.id, number=0, protocol=PortProtocol.TCP, state=PortState.OPEN))
    with pytest.raises(IntegrityError):
        db.flush()
    db.rollback()

    p = _project(db)
    h = _host(db, p)
    db.add(Port(host_id=h.id, number=443, protocol=PortProtocol.TCP, state=PortState.OPEN))
    db.flush()
    db.add(Port(host_id=h.id, number=443, protocol=PortProtocol.TCP, state=PortState.CLOSED))
    with pytest.raises(IntegrityError):
        db.flush()
    db.rollback()

    p = _project(db)
    h = _host(db, p)
    db.add(Port(host_id=h.id, number=443, protocol=PortProtocol.TCP, state=PortState.OPEN))
    db.add(Port(host_id=h.id, number=443, protocol=PortProtocol.UDP, state=PortState.OPEN))
    db.flush()  # same number on another protocol is valid


def test_cvss_range(db: Session) -> None:
    p = _project(db)
    h = _host(db, p)
    db.add(
        Vulnerability(
            project_id=p.id, host_id=h.id, title="v", severity=Severity.HIGH, cvss_score=10.1
        )
    )
    with pytest.raises(IntegrityError):
        db.flush()


def test_evidence_needs_exactly_one_parent(db: Session) -> None:
    p = _project(db)
    db.add(Evidence(project_id=p.id, kind=EvidenceKind.TEXT, title="e", content="x"))
    with pytest.raises(IntegrityError):
        db.flush()


def test_note_at_most_one_target(db: Session) -> None:
    p = _project(db)
    h = _host(db, p)
    f = Finding(project_id=p.id, title="f", severity=Severity.LOW, status=FindingStatus.OPEN)
    db.add(f)
    db.flush()
    db.add(Note(project_id=p.id, body="n", host_id=h.id, finding_id=f.id))
    with pytest.raises(IntegrityError):
        db.flush()


def test_deleting_project_cascades(db: Session) -> None:
    p = _project(db)
    h = _host(db, p)
    db.add(Port(host_id=h.id, number=22, protocol=PortProtocol.TCP, state=PortState.OPEN))
    db.flush()
    db.delete(p)
    db.flush()
    assert db.query(Host).count() == 0
    assert db.query(Port).count() == 0


def test_naive_datetimes_rejected(db: Session) -> None:
    from datetime import datetime

    p = _project(db)
    db.add(Host(project_id=p.id, name="h", ip_address="1.1.1.1", last_seen_at=datetime(2026, 1, 1)))
    with pytest.raises(Exception, match="Naive"):
        db.flush()
