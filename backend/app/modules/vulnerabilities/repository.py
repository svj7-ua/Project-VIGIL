from __future__ import annotations

import uuid
from typing import Literal

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.modules.findings.models import Evidence, finding_vulnerabilities
from app.modules.hosts.models import Host
from app.modules.ports.models import Port
from app.modules.vulnerabilities.models import Vulnerability
from app.shared.enums import INACTIVE_VULNERABILITY_STATUSES, Severity, VulnerabilityStatus
from app.shared.pagination import PageParams
from app.shared.persistence import escape_like

Sort = Literal["severity", "newest", "oldest", "title"]

SEVERITY_RANK = case(
    {
        Severity.CRITICAL: 0,
        Severity.HIGH: 1,
        Severity.MEDIUM: 2,
        Severity.LOW: 3,
        Severity.INFO: 4,
    },
    value=Vulnerability.severity,
)


def get(db: Session, project_id: uuid.UUID, vuln_id: uuid.UUID) -> Vulnerability | None:
    return db.scalar(
        select(Vulnerability).where(
            Vulnerability.id == vuln_id, Vulnerability.project_id == project_id
        )
    )


def search(
    db: Session,
    project_id: uuid.UUID,
    page: PageParams,
    *,
    q: str | None,
    severity: Severity | None,
    status: VulnerabilityStatus | None,
    active: bool,
    host_id: uuid.UUID | None,
    port_id: uuid.UUID | None,
    cve: str | None,
    sort: Sort,
) -> tuple[list[Vulnerability], int]:
    stmt = select(Vulnerability).where(Vulnerability.project_id == project_id)
    if q:
        like = f"%{escape_like(q)}%"
        stmt = stmt.where(
            Vulnerability.title.ilike(like, escape="\\")
            | Vulnerability.description.ilike(like, escape="\\")
            | Vulnerability.cve_id.ilike(like, escape="\\")
        )
    if severity is not None:
        stmt = stmt.where(Vulnerability.severity == severity)
    if status is not None:
        stmt = stmt.where(Vulnerability.status == status)
    if active:
        stmt = stmt.where(Vulnerability.status.not_in(INACTIVE_VULNERABILITY_STATUSES))
    if host_id is not None:
        stmt = stmt.where(Vulnerability.host_id == host_id)
    if port_id is not None:
        stmt = stmt.where(Vulnerability.port_id == port_id)
    if cve:
        stmt = stmt.where(Vulnerability.cve_id == cve.strip().upper())

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    order = {
        "severity": (SEVERITY_RANK, Vulnerability.discovered_at.desc()),
        "newest": (Vulnerability.discovered_at.desc(),),
        "oldest": (Vulnerability.discovered_at.asc(),),
        "title": (func.lower(Vulnerability.title),),
    }[sort]
    rows = db.scalars(
        stmt.order_by(*order, Vulnerability.id).limit(page.limit).offset(page.offset)
    ).all()
    return list(rows), total


def display_info(
    db: Session, vulns: list[Vulnerability]
) -> tuple[
    dict[uuid.UUID, Host], dict[uuid.UUID, Port], dict[uuid.UUID, int], dict[uuid.UUID, int]
]:
    """Hosts, ports and evidence/finding counts for a batch of vulnerabilities."""
    if not vulns:
        return {}, {}, {}, {}
    hosts = {
        h.id: h for h in db.scalars(select(Host).where(Host.id.in_({v.host_id for v in vulns})))
    }
    port_ids = {v.port_id for v in vulns if v.port_id}
    ports = (
        {p.id: p for p in db.scalars(select(Port).where(Port.id.in_(port_ids)))} if port_ids else {}
    )
    ids = [v.id for v in vulns]
    evidence = {
        vid: n
        for vid, n in db.execute(
            select(Evidence.vulnerability_id, func.count())
            .where(Evidence.vulnerability_id.in_(ids))
            .group_by(Evidence.vulnerability_id)
        )
    }
    findings = {
        vid: n
        for vid, n in db.execute(
            select(finding_vulnerabilities.c.vulnerability_id, func.count())
            .where(finding_vulnerabilities.c.vulnerability_id.in_(ids))
            .group_by(finding_vulnerabilities.c.vulnerability_id)
        )
    }
    return hosts, ports, evidence, findings
