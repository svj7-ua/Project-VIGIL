"""Project-wide search: case-insensitive substring match with bound, escaped LIKE patterns."""

from __future__ import annotations

import re
import uuid

from sqlalchemy import ColumnElement, String, cast, func, or_, select
from sqlalchemy.orm import Session, aliased

from app.modules.findings.models import Finding
from app.modules.hosts.models import Host
from app.modules.notes.models import Note
from app.modules.ports.models import Port, Service
from app.modules.search.schemas import SearchGroup, SearchHit, SearchOut
from app.modules.targets.models import Target
from app.modules.vulnerabilities.models import Vulnerability
from app.shared.persistence import escape_like

SNIPPET = 140


_CVE_LIKE = re.compile(r"[A-Za-z0-9-]+")


def _like(columns: list, pattern: str) -> ColumnElement[bool]:
    return or_(*[c.ilike(pattern, escape="\\") for c in columns])


def _snippet(text: str) -> str:
    one_line = " ".join(text.split())
    return one_line if len(one_line) <= SNIPPET else one_line[: SNIPPET - 1] + "…"


def search_project(db: Session, project_id: uuid.UUID, q: str, limit: int) -> SearchOut:
    pattern = f"%{escape_like(q)}%"
    groups: list[SearchGroup] = []

    def add(kind, stmt, total_stmt, build) -> None:
        total = db.scalar(total_stmt) or 0
        if total:
            rows = db.execute(stmt.limit(limit)).all()
            groups.append(SearchGroup(kind=kind, total=total, items=[build(*r) for r in rows]))

    # Targets
    cond = (Target.project_id == project_id) & _like([Target.value, Target.label], pattern)
    add(
        "target",
        select(Target.id, Target.value, Target.label).where(cond).order_by(Target.value),
        select(func.count()).select_from(Target).where(cond),
        lambda i, value, label: SearchHit(
            kind="target", id=i, title=value, detail=label, link_kind="target", link_id=i
        ),
    )

    # Hosts
    cond = (Host.project_id == project_id) & _like(
        [Host.name, Host.ip_address, Host.hostname, Host.os_name], pattern
    )
    add(
        "host",
        select(Host.id, Host.name, Host.ip_address).where(cond).order_by(Host.name),
        select(func.count()).select_from(Host).where(cond),
        lambda i, name, ip: SearchHit(
            kind="host", id=i, title=name, detail=ip, link_kind="host", link_id=i
        ),
    )

    # Services (their host is derived from the port)
    columns = [Service.name, Service.product, Service.version]
    if _CVE_LIKE.fullmatch(q):  # the CVE list is raw JSON: only match terms that can be a CVE id
        columns.append(cast(Service.cves, String))
    cond = (Host.project_id == project_id) & _like(columns, pattern)
    base = select(Service.id, Service.name, Service.product, Service.version, Port, Host.name)
    joined = (
        base.join(Port, Port.id == Service.port_id).join(Host, Host.id == Port.host_id).where(cond)
    )
    count = (
        select(func.count())
        .select_from(Service)
        .join(Port, Port.id == Service.port_id)
        .join(Host, Host.id == Port.host_id)
        .where(cond)
    )

    def service_hit(i, name, product, version, port, host_name):
        label = " ".join(x for x in (name, product, version) if x)
        return SearchHit(
            kind="service",
            id=i,
            title=label,
            detail=f"{host_name}:{port.number}/{port.protocol.value}",
            link_kind="host",
            link_id=port.host_id,
        )

    add("service", joined.order_by(Service.name, Host.name, Port.number), count, service_hit)

    # Vulnerabilities
    cond = (Vulnerability.project_id == project_id) & _like(
        [
            Vulnerability.title,
            Vulnerability.description,
            Vulnerability.cve_id,
            Vulnerability.cwe_id,
        ],
        pattern,
    )
    add(
        "vulnerability",
        select(Vulnerability.id, Vulnerability.title, Vulnerability.cve_id, Vulnerability.severity)
        .where(cond)
        .order_by(Vulnerability.discovered_at.desc(), Vulnerability.id),
        select(func.count()).select_from(Vulnerability).where(cond),
        lambda i, title, cve, sev: SearchHit(
            kind="vulnerability",
            id=i,
            title=title,
            detail=cve,
            severity=sev.value,
            link_kind="vulnerability",
            link_id=i,
        ),
    )

    # Findings
    cond = (Finding.project_id == project_id) & _like(
        [Finding.title, Finding.description, Finding.impact], pattern
    )
    add(
        "finding",
        select(Finding.id, Finding.title, Finding.severity)
        .where(cond)
        .order_by(Finding.updated_at.desc(), Finding.id),
        select(func.count()).select_from(Finding).where(cond),
        lambda i, title, sev: SearchHit(
            kind="finding",
            id=i,
            title=title,
            severity=sev.value,
            link_kind="finding",
            link_id=i,
        ),
    )

    # Notes: the hit links to what the note hangs from (a port's note links to its host).
    cond = (Note.project_id == project_id) & _like([Note.body], pattern)
    service_port = aliased(Port)
    note_stmt = (
        select(
            Note.id,
            Note.body,
            Note.host_id,
            func.coalesce(Port.host_id, service_port.host_id),
            Note.vulnerability_id,
            Note.finding_id,
        )
        .outerjoin(Port, Port.id == Note.port_id)
        .outerjoin(Service, Service.id == Note.service_id)
        .outerjoin(service_port, service_port.id == Service.port_id)
        .where(cond)
        .order_by(Note.created_at.desc(), Note.id)
    )

    def note_hit(i, body, host_id, port_host_id, vuln_id, finding_id):
        if vuln_id:
            link: tuple = ("vulnerability", vuln_id)
        elif finding_id:
            link = ("finding", finding_id)
        elif host_id or port_host_id:
            link = ("host", host_id or port_host_id)
        else:
            link = ("project", None)
        return SearchHit(
            kind="note", id=i, title=_snippet(body), link_kind=link[0], link_id=link[1]
        )

    add("note", note_stmt, select(func.count()).select_from(Note).where(cond), note_hit)

    return SearchOut(q=q, groups=groups)
