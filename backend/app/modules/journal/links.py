"""Resolve and validate the asset links shared by journal entries and credentials."""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import NotFoundError, ValidationFailedError
from app.modules.findings import repository as findings_repo
from app.modules.hosts import service as hosts_service
from app.modules.ports import repository as ports_repo
from app.modules.ports.models import Service
from app.modules.projects.service import ProjectContext
from app.modules.vulnerabilities import repository as vulns_repo


@dataclass
class Links:
    host_id: uuid.UUID | None = None
    port_id: uuid.UUID | None = None
    service_id: uuid.UUID | None = None
    vulnerability_id: uuid.UUID | None = None
    finding_id: uuid.UUID | None = None
    target_label: str | None = None
    port_label: str | None = None


def resolve(
    db: Session,
    ctx: ProjectContext,
    *,
    host_id: uuid.UUID | None = None,
    port_id: uuid.UUID | None = None,
    vulnerability_id: uuid.UUID | None = None,
    finding_id: uuid.UUID | None = None,
) -> Links:
    """Check every referenced asset belongs to *this* project and fill in what follows from it:
    a port implies its host and service, a vulnerability implies its host and port."""
    pid = ctx.project.id
    out = Links(vulnerability_id=vulnerability_id, finding_id=finding_id)

    if vulnerability_id is not None:
        vuln = vulns_repo.get(db, pid, vulnerability_id)
        if vuln is None:
            raise NotFoundError("vulnerability.not_found")
        if host_id is None and port_id is None:
            host_id, port_id = vuln.host_id, vuln.port_id
        elif (host_id is not None and host_id != vuln.host_id) or (
            port_id is not None and vuln.port_id is not None and port_id != vuln.port_id
        ):
            raise ValidationFailedError("journal.vuln_host_mismatch")
    if finding_id is not None and findings_repo.get(db, pid, finding_id) is None:
        raise NotFoundError("finding.not_found")

    host = None
    if port_id is not None:
        found = ports_repo.get_with_host(db, pid, port_id)
        if found is None:
            raise NotFoundError("port.not_found")
        port, host = found
        if host_id is not None and host_id != host.id:
            raise ValidationFailedError("journal.port_host_mismatch")
        out.port_id = port.id
        out.service_id = db.scalar(select(Service.id).where(Service.port_id == port.id))
        out.port_label = f"{port.number}/{port.protocol.value}"
    elif host_id is not None:
        host = hosts_service.get_host(db, ctx, host_id)

    if host is not None:
        out.host_id = host.id
        out.target_label = host.ip_address or host.hostname or host.name
    return out
