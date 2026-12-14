from __future__ import annotations

import uuid

from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from app.modules.hosts.models import Host
from app.modules.ports.models import Port, PortObservation, Service
from app.shared.enums import PortProtocol, PortState
from app.shared.pagination import PageParams
from app.shared.persistence import escape_like


def get_with_host(
    db: Session, project_id: uuid.UUID, port_id: uuid.UUID
) -> tuple[Port, Host] | None:
    """A port, only if its host belongs to ``project_id``."""
    row = db.execute(
        select(Port, Host)
        .join(Host, Host.id == Port.host_id)
        .where(Port.id == port_id, Host.project_id == project_id)
    ).first()
    return (row[0], row[1]) if row else None


def find(db: Session, host_id: uuid.UUID, number: int, protocol: PortProtocol) -> Port | None:
    return db.scalar(
        select(Port).where(
            Port.host_id == host_id, Port.number == number, Port.protocol == protocol
        )
    )


def list_for_host(db: Session, host_id: uuid.UUID) -> list[Port]:
    return list(
        db.scalars(select(Port).where(Port.host_id == host_id).order_by(Port.number, Port.protocol))
    )


def get_service(db: Session, port_id: uuid.UUID) -> Service | None:
    return db.scalar(select(Service).where(Service.port_id == port_id))


def services_for_ports(db: Session, port_ids: list[uuid.UUID]) -> dict[uuid.UUID, Service]:
    if not port_ids:
        return {}
    return {s.port_id: s for s in db.scalars(select(Service).where(Service.port_id.in_(port_ids)))}


def search_project(
    db: Session,
    project_id: uuid.UUID,
    page: PageParams,
    *,
    q: str | None = None,
    state: PortState | None = None,
    protocol: PortProtocol | None = None,
    host_id: uuid.UUID | None = None,
    outdated: bool | None = None,
    misconfigured: bool | None = None,
) -> tuple[list[tuple[Port, Host]], int]:
    stmt = (
        select(Port, Host)
        .join(Host, Host.id == Port.host_id)
        .outerjoin(Service, Service.port_id == Port.id)
        .where(Host.project_id == project_id)
    )
    if q:
        like = f"%{escape_like(q)}%"
        conditions = [
            Service.name.ilike(like, escape="\\"),
            Service.product.ilike(like, escape="\\"),
            Service.version.ilike(like, escape="\\"),
            Host.name.ilike(like, escape="\\"),
        ]
        if q.strip().isdigit():
            conditions.append(Port.number == int(q.strip()))
        stmt = stmt.where(or_(*conditions))
    if state is not None:
        stmt = stmt.where(Port.state == state)
    if protocol is not None:
        stmt = stmt.where(Port.protocol == protocol)
    if host_id is not None:
        stmt = stmt.where(Port.host_id == host_id)
    if outdated is not None:
        stmt = stmt.where(func.coalesce(Service.is_outdated, False) == outdated)
    if misconfigured is not None:
        stmt = stmt.where(func.coalesce(Service.is_misconfigured, False) == misconfigured)

    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.execute(
        stmt.order_by(Host.name, Port.number, Port.protocol).limit(page.limit).offset(page.offset)
    ).all()
    return [(r[0], r[1]) for r in rows], total


def observations(
    db: Session, port_id: uuid.UUID, page: PageParams
) -> tuple[list[PortObservation], int]:
    base = select(PortObservation).where(PortObservation.port_id == port_id)
    total = db.scalar(select(func.count()).select_from(base.subquery())) or 0
    rows = db.scalars(
        base.order_by(PortObservation.observed_at.desc(), PortObservation.id)
        .limit(page.limit)
        .offset(page.offset)
    ).all()
    return list(rows), total
