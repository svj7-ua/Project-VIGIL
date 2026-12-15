"""Port and service tracking.

Every create/update appends an immutable :class:`PortObservation`; the ``ports`` row only
holds the *current* state. Deleting a port keeps its history (see the model docstring).
"""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.database import utcnow
from app.core.errors import ConflictError, NotFoundError
from app.modules.activity import service as activity
from app.modules.hosts import service as hosts_service
from app.modules.hosts.models import Host
from app.modules.ports import repository as repo
from app.modules.ports.models import Port, PortObservation, Service
from app.modules.ports.schemas import (
    ObservationOut,
    PortCreate,
    PortOut,
    PortUpdate,
    ProjectPortOut,
    ServiceIn,
    ServiceOut,
)
from app.modules.projects.service import ProjectContext
from app.modules.vulnerabilities.models import Vulnerability
from app.shared.enums import ObservationSource, PortProtocol, PortState
from app.shared.pagination import Page, PageParams
from app.shared.persistence import flush_or_conflict

_SERVICE_FIELDS = (
    "name",
    "product",
    "version",
    "banner",
    "extra_info",
    "config_observations",
    "references",
    "cves",
    "is_outdated",
    "is_misconfigured",
)


def _label(host: Host, port: Port) -> str:
    return f"{host.name}:{port.number}/{port.protocol.value}"


def _clean_references(refs: list[str]) -> list[str]:
    return list(dict.fromkeys(r for r in (x.strip() for x in refs) if r))


def _flat(port: Port, service: Service | None) -> dict[str, Any]:
    """Current state as flat ``field -> value`` pairs, for activity diffs."""
    out: dict[str, Any] = {"state": port.state}
    for field in _SERVICE_FIELDS:
        out[f"service.{field}"] = getattr(service, field) if service else None
    return out


def _apply_service(db: Session, port: Port, existing: Service | None, data: ServiceIn) -> Service:
    values = data.model_dump()
    values["references"] = _clean_references(values["references"])
    values["cves"] = _clean_references(values["cves"])  # already normalised; drop duplicates
    for key in ("product", "version", "banner"):
        values[key] = values[key] or None
    if existing is None:
        existing = Service(port_id=port.id, **values)
        db.add(existing)
    else:
        for key, value in values.items():
            setattr(existing, key, value)
    return existing


def _observe(
    db: Session,
    port: Port,
    service: Service | None,
    ctx: ProjectContext,
    host: Host,
    source: ObservationSource = ObservationSource.MANUAL,
) -> None:
    """Append a snapshot and bump the ``last_seen`` timestamps of the port and its host."""
    now = utcnow()
    port.last_seen_at = now
    host.last_seen_at = now
    db.add(
        PortObservation(
            port_id=port.id,
            host_id=port.host_id,
            number=port.number,
            protocol=port.protocol,
            observed_at=now,
            state=port.state,
            service_name=service.name if service else None,
            service_product=service.product if service else None,
            service_version=service.version if service else None,
            banner=service.banner if service else None,
            source=source,
            user_id=ctx.user.id,
        )
    )


def _port_out(port: Port, service: Service | None) -> PortOut:
    return PortOut(
        **{n: getattr(port, n) for n in PortOut.model_fields if n != "service"},
        service=ServiceOut.model_validate(service) if service else None,
    )


def get_port(db: Session, ctx: ProjectContext, port_id: uuid.UUID) -> tuple[Port, Host]:
    found = repo.get_with_host(db, ctx.project.id, port_id)
    if found is None:
        raise NotFoundError("port.not_found")
    return found


def port_detail(db: Session, ctx: ProjectContext, port_id: uuid.UUID) -> PortOut:
    port, _ = get_port(db, ctx, port_id)
    return _port_out(port, repo.get_service(db, port.id))


def list_for_host(db: Session, ctx: ProjectContext, host_id: uuid.UUID) -> list[PortOut]:
    host = hosts_service.get_host(db, ctx, host_id)
    ports = repo.list_for_host(db, host.id)
    services = repo.services_for_ports(db, [p.id for p in ports])
    return [_port_out(p, services.get(p.id)) for p in ports]


def list_for_project(
    db: Session,
    ctx: ProjectContext,
    page: PageParams,
    *,
    q: str | None,
    state: PortState | None,
    protocol: PortProtocol | None,
    host_id: uuid.UUID | None,
    outdated: bool | None,
    misconfigured: bool | None,
) -> Page[ProjectPortOut]:
    rows, total = repo.search_project(
        db,
        ctx.project.id,
        page,
        q=q,
        state=state,
        protocol=protocol,
        host_id=host_id,
        outdated=outdated,
        misconfigured=misconfigured,
    )
    services = repo.services_for_ports(db, [p.id for p, _ in rows])
    items = [
        ProjectPortOut(
            **_port_out(p, services.get(p.id)).model_dump(),
            host_name=h.name,
            host_ip_address=h.ip_address,
            host_hostname=h.hostname,
        )
        for p, h in rows
    ]
    return Page[ProjectPortOut](items=items, total=total, limit=page.limit, offset=page.offset)


def create_port(
    db: Session,
    ctx: ProjectContext,
    host_id: uuid.UUID,
    data: PortCreate,
    source: ObservationSource = ObservationSource.MANUAL,
) -> PortOut:
    host = hosts_service.get_host(db, ctx, host_id)
    if repo.find(db, host.id, data.number, data.protocol):
        raise ConflictError("port.duplicate")

    now = utcnow()
    port = Port(
        host_id=host.id,
        number=data.number,
        protocol=data.protocol,
        state=data.state,
        first_seen_at=now,
        last_seen_at=now,
    )
    db.add(port)
    flush_or_conflict(db, "port.duplicate")
    service = _apply_service(db, port, None, data.service) if data.service else None
    db.flush()
    _observe(db, port, service, ctx, host, source)
    activity.record(
        db,
        project_id=ctx.project.id,
        user_id=ctx.user.id,
        entity_type="port",
        entity_id=port.id,
        action="created",
        summary=_label(host, port),
        changes={"state": [None, port.state.value]},
    )
    return _port_out(port, service)


def update_port(
    db: Session,
    ctx: ProjectContext,
    port_id: uuid.UUID,
    data: PortUpdate,
    source: ObservationSource = ObservationSource.MANUAL,
) -> PortOut:
    port, host = get_port(db, ctx, port_id)
    fields = data.model_dump(exclude_unset=True)
    service = repo.get_service(db, port.id)
    old = _flat(port, service)

    if fields.get("state") is not None:
        port.state = fields["state"]
    if "service" in fields:
        if fields["service"] is None:
            if service is not None:
                db.delete(service)
                service = None
        else:
            service = _apply_service(db, port, service, data.service)  # type: ignore[arg-type]
    db.flush()

    # Every update is also an observation, even when nothing changed ("seen again").
    _observe(db, port, service, ctx, host, source)
    changes = activity.diff(old, _flat(port, service))
    if changes:
        activity.record(
            db,
            project_id=ctx.project.id,
            user_id=ctx.user.id,
            entity_type="port",
            entity_id=port.id,
            action="updated",
            summary=_label(host, port),
            changes=changes,
        )
    return _port_out(port, service)


def delete_port(db: Session, ctx: ProjectContext, port_id: uuid.UUID) -> None:
    port, host = get_port(db, ctx, port_id)
    activity.record(
        db,
        project_id=ctx.project.id,
        user_id=ctx.user.id,
        entity_type="port",
        entity_id=port.id,
        action="deleted",
        summary=_label(host, port),
    )
    # Vulnerabilities on this port fall back to "whole host" (port_id -> NULL): say so in their
    # own history instead of letting them change silently.
    label = _label(host, port)
    for vuln in db.scalars(
        select(Vulnerability).where(
            Vulnerability.project_id == ctx.project.id, Vulnerability.port_id == port.id
        )
    ):
        activity.record(
            db,
            project_id=ctx.project.id,
            user_id=ctx.user.id,
            entity_type="vulnerability",
            entity_id=vuln.id,
            action="updated",
            summary=vuln.title,
            changes={"port": [label, None]},
        )
    # The service goes with the port (CASCADE); observations are kept (port_id -> NULL).
    db.delete(port)


def history(
    db: Session, ctx: ProjectContext, port_id: uuid.UUID, page: PageParams
) -> Page[ObservationOut]:
    port, _ = get_port(db, ctx, port_id)
    rows, total = repo.observations(db, port.id, page)
    return Page[ObservationOut](
        items=[ObservationOut.model_validate(r) for r in rows],
        total=total,
        limit=page.limit,
        offset=page.offset,
    )
