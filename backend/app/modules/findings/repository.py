from __future__ import annotations

import uuid
from collections import defaultdict
from typing import Literal

from sqlalchemy import case, delete, func, insert, select
from sqlalchemy.orm import Session

from app.modules.findings.models import Evidence, Finding, FindingAsset, finding_vulnerabilities
from app.modules.hosts.models import Host
from app.modules.ports.models import Port
from app.modules.vulnerabilities.models import Vulnerability
from app.shared.enums import FindingStatus, Severity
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
    value=Finding.severity,
)


def get(db: Session, project_id: uuid.UUID, finding_id: uuid.UUID) -> Finding | None:
    return db.scalar(
        select(Finding).where(Finding.id == finding_id, Finding.project_id == project_id)
    )


def search(
    db: Session,
    project_id: uuid.UUID,
    page: PageParams,
    *,
    q: str | None,
    severity: Severity | None,
    status: FindingStatus | None,
    host_id: uuid.UUID | None,
    vulnerability_id: uuid.UUID | None,
    sort: Sort,
) -> tuple[list[Finding], int]:
    stmt = select(Finding).where(Finding.project_id == project_id)
    if q:
        like = f"%{escape_like(q)}%"
        stmt = stmt.where(
            Finding.title.ilike(like, escape="\\") | Finding.description.ilike(like, escape="\\")
        )
    if severity is not None:
        stmt = stmt.where(Finding.severity == severity)
    if status is not None:
        stmt = stmt.where(Finding.status == status)
    if host_id is not None:
        stmt = stmt.where(
            Finding.id.in_(select(FindingAsset.finding_id).where(FindingAsset.host_id == host_id))
        )
    if vulnerability_id is not None:
        stmt = stmt.where(
            Finding.id.in_(
                select(finding_vulnerabilities.c.finding_id).where(
                    finding_vulnerabilities.c.vulnerability_id == vulnerability_id
                )
            )
        )
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    order = {
        "severity": (SEVERITY_RANK, Finding.created_at.desc()),
        "newest": (Finding.created_at.desc(),),
        "oldest": (Finding.created_at.asc(),),
        "title": (func.lower(Finding.title),),
    }[sort]
    rows = db.scalars(stmt.order_by(*order, Finding.id).limit(page.limit).offset(page.offset)).all()
    return list(rows), total


def assets_for(
    db: Session, finding_ids: list[uuid.UUID]
) -> dict[uuid.UUID, list[tuple[FindingAsset, Host, Port | None]]]:
    out: dict[uuid.UUID, list[tuple[FindingAsset, Host, Port | None]]] = defaultdict(list)
    if not finding_ids:
        return out
    rows = db.execute(
        select(FindingAsset, Host, Port)
        .join(Host, Host.id == FindingAsset.host_id)
        .outerjoin(Port, Port.id == FindingAsset.port_id)
        .where(FindingAsset.finding_id.in_(finding_ids))
        .order_by(Host.name, Port.number)
    )
    for asset, host, port in rows:
        out[asset.finding_id].append((asset, host, port))
    return out


def vulnerabilities_for(
    db: Session, finding_ids: list[uuid.UUID]
) -> dict[uuid.UUID, list[Vulnerability]]:
    out: dict[uuid.UUID, list[Vulnerability]] = defaultdict(list)
    if not finding_ids:
        return out
    rows = db.execute(
        select(finding_vulnerabilities.c.finding_id, Vulnerability)
        .join(Vulnerability, Vulnerability.id == finding_vulnerabilities.c.vulnerability_id)
        .where(finding_vulnerabilities.c.finding_id.in_(finding_ids))
        .order_by(SEVERITY_FOR_VULN, Vulnerability.title)
    )
    for finding_id, vuln in rows:
        out[finding_id].append(vuln)
    return out


SEVERITY_FOR_VULN = case(
    {
        Severity.CRITICAL: 0,
        Severity.HIGH: 1,
        Severity.MEDIUM: 2,
        Severity.LOW: 3,
        Severity.INFO: 4,
    },
    value=Vulnerability.severity,
)


def evidence_counts(db: Session, finding_ids: list[uuid.UUID]) -> dict[uuid.UUID, int]:
    if not finding_ids:
        return {}
    return {
        fid: n
        for fid, n in db.execute(
            select(Evidence.finding_id, func.count())
            .where(Evidence.finding_id.in_(finding_ids))
            .group_by(Evidence.finding_id)
        )
    }


def existing_asset_rows(db: Session, finding_id: uuid.UUID) -> list[FindingAsset]:
    return list(db.scalars(select(FindingAsset).where(FindingAsset.finding_id == finding_id)))


def project_vulnerability_ids(
    db: Session, project_id: uuid.UUID, ids: set[uuid.UUID]
) -> set[uuid.UUID]:
    """Those of ``ids`` that are vulnerabilities of the project."""
    if not ids:
        return set()
    return set(
        db.scalars(
            select(Vulnerability.id).where(
                Vulnerability.project_id == project_id, Vulnerability.id.in_(ids)
            )
        )
    )


def linked_vulnerability_ids(db: Session, finding_id: uuid.UUID) -> set[uuid.UUID]:
    return set(
        db.scalars(
            select(finding_vulnerabilities.c.vulnerability_id).where(
                finding_vulnerabilities.c.finding_id == finding_id
            )
        )
    )


def link_vulnerabilities(db: Session, finding_id: uuid.UUID, ids: set[uuid.UUID]) -> None:
    if ids:
        db.execute(
            insert(finding_vulnerabilities),
            [{"finding_id": finding_id, "vulnerability_id": vid} for vid in sorted(ids, key=str)],
        )


def unlink_vulnerabilities(db: Session, finding_id: uuid.UUID, ids: set[uuid.UUID]) -> None:
    if ids:
        db.execute(
            delete(finding_vulnerabilities).where(
                finding_vulnerabilities.c.finding_id == finding_id,
                finding_vulnerabilities.c.vulnerability_id.in_(ids),
            )
        )
