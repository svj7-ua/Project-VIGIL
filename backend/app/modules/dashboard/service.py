"""Project overview: counts and groupings computed in SQL, always scoped to one project."""

from __future__ import annotations

import uuid

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.modules.activity import service as activity
from app.modules.dashboard.schemas import Counts, DashboardOut, NamedCount, RecentAsset
from app.modules.findings.models import Evidence, Finding
from app.modules.hosts.models import Host
from app.modules.ports.models import Port, Service
from app.modules.targets.models import Target
from app.modules.vulnerabilities.models import Vulnerability
from app.shared.enums import (
    INACTIVE_VULNERABILITY_STATUSES,
    FindingStatus,
    HostStatus,
    PortState,
    Severity,
    VulnerabilityStatus,
)

RECENT_ASSETS = 8
RECENT_ACTIVITY = 10
TOP_SERVICES = 5


def _count(db: Session, stmt) -> int:
    return db.scalar(stmt) or 0


def _grouped(db: Session, column, where, order: list[str]) -> list[NamedCount]:
    """``COUNT(*) GROUP BY column`` in a fixed order, with zeros included."""
    found = {
        (k.value if hasattr(k, "value") else str(k)): n
        for k, n in db.execute(select(column, func.count()).where(*where).group_by(column))
    }
    return [NamedCount(key=k, count=found.get(k, 0)) for k in order]


def build_dashboard(db: Session, project_id: uuid.UUID) -> DashboardOut:
    host_ids = select(Host.id).where(Host.project_id == project_id)
    port_ids = select(Port.id).where(Port.host_id.in_(host_ids))
    active = Vulnerability.status.not_in(INACTIVE_VULNERABILITY_STATUSES)

    counts = Counts(
        targets=_count(db, select(func.count()).where(Target.project_id == project_id)),
        hosts=_count(db, select(func.count()).where(Host.project_id == project_id)),
        hosts_up=_count(
            db,
            select(func.count()).where(Host.project_id == project_id, Host.status == HostStatus.UP),
        ),
        open_ports=_count(
            db,
            select(func.count()).where(Port.host_id.in_(host_ids), Port.state == PortState.OPEN),
        ),
        services=_count(db, select(func.count()).where(Service.port_id.in_(port_ids))),
        vulnerabilities=_count(
            db, select(func.count()).where(Vulnerability.project_id == project_id, active)
        ),
        findings=_count(db, select(func.count()).where(Finding.project_id == project_id)),
        evidence=_count(db, select(func.count()).where(Evidence.project_id == project_id)),
    )

    top = db.execute(
        select(func.lower(Service.name), func.count().label("n"))
        .where(Service.port_id.in_(port_ids))
        .group_by(func.lower(Service.name))
        .order_by(func.count().desc(), func.lower(Service.name))
        .limit(TOP_SERVICES)
    )

    return DashboardOut(
        counts=counts,
        vulnerabilities_by_severity=_grouped(
            db,
            Vulnerability.severity,
            (Vulnerability.project_id == project_id, active),
            [s.value for s in Severity],
        ),
        vulnerabilities_by_status=_grouped(
            db,
            Vulnerability.status,
            (Vulnerability.project_id == project_id,),
            [s.value for s in VulnerabilityStatus],
        ),
        findings_by_status=_grouped(
            db,
            Finding.status,
            (Finding.project_id == project_id,),
            [s.value for s in FindingStatus],
        ),
        top_services=[NamedCount(key=name, count=n) for name, n in top],
        recent_assets=_recent_assets(db, project_id),
        recent_activity=activity.recent(db, project_id, RECENT_ACTIVITY),
    )


def _recent_assets(db: Session, project_id: uuid.UUID) -> list[RecentAsset]:
    hosts = db.scalars(
        select(Host)
        .where(Host.project_id == project_id)
        .order_by(Host.first_seen_at.desc(), Host.id)
        .limit(RECENT_ASSETS)
    )
    ports = db.execute(
        select(Port, Host.name, Service.name)
        .join(Host, Host.id == Port.host_id)
        .outerjoin(Service, Service.port_id == Port.id)
        .where(Host.project_id == project_id)
        .order_by(Port.first_seen_at.desc(), Port.id)
        .limit(RECENT_ASSETS)
    )
    items = [
        RecentAsset(
            kind="host",
            id=h.id,
            host_id=h.id,
            label=h.name,
            detail=h.ip_address,
            first_seen_at=h.first_seen_at,
        )
        for h in hosts
    ] + [
        RecentAsset(
            kind="port",
            id=p.id,
            host_id=p.host_id,
            label=f"{host_name}:{p.number}/{p.protocol.value}",
            detail=service_name,
            first_seen_at=p.first_seen_at,
        )
        for p, host_name, service_name in ports
    ]
    items.sort(key=lambda a: a.first_seen_at, reverse=True)
    return items[:RECENT_ASSETS]
