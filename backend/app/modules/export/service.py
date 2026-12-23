"""Project export (JSON and CSV). Everything is read with a ``project_id`` filter."""

from __future__ import annotations

import re
import uuid
from datetime import UTC, date, datetime
from enum import Enum
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app import __version__
from app.core.errors import NotFoundError
from app.modules.activity.models import ActivityEvent
from app.modules.auth.models import User
from app.modules.commands.models import SavedCommand
from app.modules.findings.models import (
    Attachment,
    Evidence,
    Finding,
    FindingAsset,
    finding_vulnerabilities,
)
from app.modules.flags.models import CtfFlag
from app.modules.hosts.models import Host, Tag, host_tags
from app.modules.journal.models import JournalAttachment, JournalEntry
from app.modules.notes.models import Note
from app.modules.ports.models import Port, PortObservation, Service
from app.modules.projects.models import Project
from app.modules.targets.models import Target
from app.modules.vulnerabilities.models import Vulnerability
from app.shared.csv_safe import build_csv

EXPORT_VERSION = 1
CSV_ENTITIES = ("hosts", "ports", "vulnerabilities", "findings")
# Never exported: where the file lives on this machine.
_HIDDEN = {"storage_key"}


def _plain(value: Any) -> Any:
    if isinstance(value, Enum):
        return value.value
    if isinstance(value, datetime):
        return value.astimezone(UTC).isoformat() if value.tzinfo else value.isoformat()
    if isinstance(value, date | uuid.UUID):
        return value.isoformat() if isinstance(value, date) else str(value)
    return value


def row_dict(obj: Any) -> dict[str, Any]:
    """All the columns of an ORM row as JSON-ready values."""
    return {
        c.key: _plain(getattr(obj, c.key)) for c in obj.__table__.columns if c.key not in _HIDDEN
    }


def _all(db: Session, model, project_id: uuid.UUID, order) -> list:
    return list(db.scalars(select(model).where(model.project_id == project_id).order_by(*order)))


def _hosts(db: Session, project_id: uuid.UUID) -> list[Host]:
    return _all(db, Host, project_id, (Host.name, Host.id))


def _tags_by_host(db: Session, project_id: uuid.UUID) -> dict[uuid.UUID, list[str]]:
    out: dict[uuid.UUID, list[str]] = {}
    rows = db.execute(
        select(host_tags.c.host_id, Tag.name)
        .join(Tag, Tag.id == host_tags.c.tag_id)
        .where(Tag.project_id == project_id)
        .order_by(Tag.name)
    )
    for host_id, name in rows:
        out.setdefault(host_id, []).append(name)
    return out


def _ports_with_hosts(db: Session, project_id: uuid.UUID):
    return db.execute(
        select(Port, Host, Service)
        .join(Host, Host.id == Port.host_id)
        .outerjoin(Service, Service.port_id == Port.id)
        .where(Host.project_id == project_id)
        .order_by(Host.name, Port.number, Port.protocol)
    ).all()


_USER_KEYS = ("created_by", "author_id", "user_id", "uploaded_by")


def _names_for_user_ids(db: Session, data: dict[str, Any]) -> None:
    """Replace internal user ids with the visible name (``created_by`` -> ``created_by_name``)."""
    sections = [v for v in data.values() if isinstance(v, list)] + [data["project"]]
    rows = [r for s in sections for r in (s if isinstance(s, list) else [s]) if isinstance(r, dict)]
    ids = {uuid.UUID(r[k]) for r in rows for k in _USER_KEYS if r.get(k)}
    names = {}
    if ids:
        for uid, display, username in db.execute(
            select(User.id, User.display_name, User.username).where(User.id.in_(ids))
        ):
            names[str(uid)] = display or username
    for r in rows:
        for k in _USER_KEYS:
            if k in r:
                r[f"{k.removesuffix('_id')}_name"] = names.get(r.pop(k) or "")


def export_json(db: Session, project: Project) -> dict[str, Any]:
    pid = project.id
    tags = _tags_by_host(db, pid)
    host_ids = select(Host.id).where(Host.project_id == pid)

    ports = []
    for port, _host, service in _ports_with_hosts(db, pid):
        d = row_dict(port)
        d["service"] = row_dict(service) if service else None
        ports.append(d)
    observations = [
        row_dict(o)
        for o in db.scalars(
            select(PortObservation)
            .where(PortObservation.host_id.in_(host_ids))
            .order_by(PortObservation.observed_at, PortObservation.id)
        )
    ]

    links: dict[uuid.UUID, list[str]] = {}
    for fid, vid in db.execute(
        select(finding_vulnerabilities.c.finding_id, finding_vulnerabilities.c.vulnerability_id)
        .join(Finding, Finding.id == finding_vulnerabilities.c.finding_id)
        .where(Finding.project_id == pid)
    ):
        links.setdefault(fid, []).append(str(vid))
    assets: dict[uuid.UUID, list[dict]] = {}
    for a in db.scalars(
        select(FindingAsset)
        .join(Finding, Finding.id == FindingAsset.finding_id)
        .where(Finding.project_id == pid)
    ):
        assets.setdefault(a.finding_id, []).append(row_dict(a))
    findings = []
    for f in _all(db, Finding, pid, (Finding.created_at, Finding.id)):
        d = row_dict(f)
        d["assets"] = assets.get(f.id, [])
        d["vulnerability_ids"] = sorted(links.get(f.id, []))
        findings.append(d)

    attachments = {
        a.id: a for a in db.scalars(select(Attachment).where(Attachment.project_id == pid))
    }
    evidence = []
    for e in _all(db, Evidence, pid, (Evidence.created_at, Evidence.id)):
        d = row_dict(e)
        att = attachments.get(e.attachment_id) if e.attachment_id else None
        d["attachment"] = (
            {
                "original_filename": att.original_filename,
                "mime_type": att.mime_type,
                "size_bytes": att.size_bytes,
                "sha256": att.sha256,
            }
            if att
            else None
        )
        evidence.append(d)

    hosts = []
    for h in _hosts(db, pid):
        d = row_dict(h)
        d["tags"] = tags.get(h.id, [])
        hosts.append(d)

    journal_files: dict[uuid.UUID, list[dict]] = {}
    for link, att in db.execute(
        select(JournalAttachment, Attachment)
        .join(Attachment, Attachment.id == JournalAttachment.attachment_id)
        .join(JournalEntry, JournalEntry.id == JournalAttachment.entry_id)
        .where(JournalEntry.project_id == pid)
        .order_by(Attachment.created_at, Attachment.id)
    ):
        journal_files.setdefault(link.entry_id, []).append(
            {
                "original_filename": att.original_filename,
                "mime_type": att.mime_type,
                "size_bytes": att.size_bytes,
                "sha256": att.sha256,
            }
        )
    journal = []
    for e in _all(db, JournalEntry, pid, (JournalEntry.occurred_at, JournalEntry.id)):
        d = row_dict(e)
        d["attachments"] = journal_files.get(e.id, [])
        journal.append(d)

    data = {
        "vigil_export_version": EXPORT_VERSION,
        "app_version": __version__,
        "exported_at": datetime.now(UTC).isoformat(),
        "note": "Attachment bytes are not included, only their metadata and SHA-256. "
        "Credentials are never exported.",
        "project": row_dict(project),
        "targets": [row_dict(t) for t in _all(db, Target, pid, (Target.value, Target.id))],
        "hosts": hosts,
        "ports": ports,
        "port_observations": observations,
        "vulnerabilities": [
            row_dict(v)
            for v in _all(db, Vulnerability, pid, (Vulnerability.discovered_at, Vulnerability.id))
        ],
        "findings": findings,
        "evidence": evidence,
        "notes": [row_dict(n) for n in _all(db, Note, pid, (Note.created_at, Note.id))],
        "journal": journal,
        "commands": [
            row_dict(c) for c in _all(db, SavedCommand, pid, (SavedCommand.name, SavedCommand.id))
        ],
        "flags": [row_dict(f) for f in _all(db, CtfFlag, pid, (CtfFlag.captured_at, CtfFlag.id))],
        "activity": [
            row_dict(a)
            for a in _all(db, ActivityEvent, pid, (ActivityEvent.occurred_at, ActivityEvent.id))
        ],
    }
    _names_for_user_ids(db, data)
    return data


def _iso(value: Any) -> Any:
    return _plain(value)


def export_csv(db: Session, project: Project, entity: str) -> str:
    pid = project.id
    if entity == "hosts":
        tags = _tags_by_host(db, pid)
        header = [
            "name", "ip_address", "hostname", "os_name", "os_version", "status",
            "tags", "first_seen_at", "last_seen_at",
        ]  # fmt: skip
        rows = [
            [h.name, h.ip_address, h.hostname, h.os_name, h.os_version, _iso(h.status),
             tags.get(h.id, []), _iso(h.first_seen_at), _iso(h.last_seen_at)]
            for h in _hosts(db, pid)
        ]  # fmt: skip
    elif entity == "ports":
        header = [
            "host", "ip_address", "port", "protocol", "state", "service", "product", "version",
            "cves",
            "outdated", "misconfigured", "first_seen_at", "last_seen_at",
        ]  # fmt: skip
        rows = [
            [h.name, h.ip_address, p.number, _iso(p.protocol), _iso(p.state),
             s.name if s else None, s.product if s else None, s.version if s else None,
             s.cves if s else [], s.is_outdated if s else None, s.is_misconfigured if s else None,
             _iso(p.first_seen_at), _iso(p.last_seen_at)]
            for p, h, s in _ports_with_hosts(db, pid)
        ]  # fmt: skip
    elif entity == "vulnerabilities":
        header = [
            "title", "severity", "status", "cvss_score", "cve", "cwe", "host", "ip_address",
            "port", "protocol", "discovered_at", "remediation", "references",
        ]  # fmt: skip
        stmt = (
            select(Vulnerability, Host, Port)
            .join(Host, Host.id == Vulnerability.host_id)
            .outerjoin(Port, Port.id == Vulnerability.port_id)
            .where(Vulnerability.project_id == pid)
            .order_by(Vulnerability.discovered_at, Vulnerability.id)
        )
        rows = [
            [v.title, _iso(v.severity), _iso(v.status), v.cvss_score, v.cve_id, v.cwe_id,
             h.name, h.ip_address, p.number if p else None, _iso(p.protocol) if p else None,
             _iso(v.discovered_at), v.remediation, v.references]
            for v, h, p in db.execute(stmt)
        ]  # fmt: skip
    elif entity == "findings":
        header = [
            "title", "severity", "status", "description", "impact", "remediation", "assets",
            "vulnerabilities", "created_at", "updated_at",
        ]  # fmt: skip
        host_names = {h.id: h.name for h in _hosts(db, pid)}
        ports = {p.id: p for p, _h, _s in _ports_with_hosts(db, pid)}
        vuln_titles = {v.id: v.title for v in _all(db, Vulnerability, pid, (Vulnerability.id,))}
        assets: dict[uuid.UUID, list[str]] = {}
        for a in db.scalars(
            select(FindingAsset)
            .join(Finding, Finding.id == FindingAsset.finding_id)
            .where(Finding.project_id == pid)
        ):
            port = ports.get(a.port_id) if a.port_id else None
            label = host_names.get(a.host_id, "?")
            if port:
                label += f":{port.number}/{port.protocol.value}"
            assets.setdefault(a.finding_id, []).append(label)
        linked: dict[uuid.UUID, list[str]] = {}
        for fid, vid in db.execute(
            select(finding_vulnerabilities.c.finding_id, finding_vulnerabilities.c.vulnerability_id)
            .join(Finding, Finding.id == finding_vulnerabilities.c.finding_id)
            .where(Finding.project_id == pid)
        ):
            if vid in vuln_titles:
                linked.setdefault(fid, []).append(vuln_titles[vid])
        rows = [
            [f.title, _iso(f.severity), _iso(f.status), f.description, f.impact, f.remediation,
             sorted(assets.get(f.id, [])), sorted(linked.get(f.id, [])),
             _iso(f.created_at), _iso(f.updated_at)]
            for f in _all(db, Finding, pid, (Finding.created_at, Finding.id))
        ]  # fmt: skip
    else:
        raise NotFoundError("export.unknown_entity")
    return build_csv(header, rows)


def filename(project: Project, suffix: str) -> str:
    """ASCII-only download name: ``vigil-<project>-<date>-<suffix>``."""
    slug = re.sub(r"[^a-z0-9]+", "-", project.name.lower()).strip("-")[:40] or "project"
    return f"vigil-{slug}-{datetime.now(UTC):%Y%m%d}-{suffix}"
