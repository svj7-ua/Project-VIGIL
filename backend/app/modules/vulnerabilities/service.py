"""Vulnerabilities: technical weaknesses affecting a host (and optionally one of its ports)."""

from __future__ import annotations

import uuid
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.database import utcnow
from app.core.errors import NotFoundError
from app.modules.activity import service as activity
from app.modules.evidence import service as evidence_service
from app.modules.hosts import service as hosts_service
from app.modules.hosts.models import Host
from app.modules.ports import repository as ports_repo
from app.modules.ports.models import Port
from app.modules.projects.service import ProjectContext
from app.modules.vulnerabilities import repository as repo
from app.modules.vulnerabilities.models import Vulnerability
from app.modules.vulnerabilities.schemas import (
    VulnerabilityCreate,
    VulnerabilityOut,
    VulnerabilityUpdate,
)
from app.shared.enums import Severity, VulnerabilityStatus
from app.shared.pagination import Page, PageParams

_TRACKED = (
    "title",
    "severity",
    "status",
    "cve_id",
    "cwe_id",
    "cvss_score",
    "cvss_vector",
    "host_id",
    "port_id",
    "remediation",
    "discovered_at",
)


def _clean_refs(refs: list[str]) -> list[str]:
    return list(dict.fromkeys(refs))


def _flat(v: Vulnerability) -> dict[str, Any]:
    return {k: getattr(v, k) for k in _TRACKED}


def resolve_asset(
    db: Session, ctx: ProjectContext, host_id: uuid.UUID, port_id: uuid.UUID | None
) -> tuple[Host, Port | None]:
    """The host must be in the project and the port must belong to that host."""
    host = hosts_service.get_host(db, ctx, host_id)
    if port_id is None:
        return host, None
    port = ports_repo.get_with_host(db, ctx.project.id, port_id)
    if port is None or port[0].host_id != host.id:
        raise NotFoundError("port.not_found")
    return host, port[0]


def get_vulnerability(db: Session, ctx: ProjectContext, vuln_id: uuid.UUID) -> Vulnerability:
    vuln = repo.get(db, ctx.project.id, vuln_id)
    if vuln is None:
        raise NotFoundError("vulnerability.not_found")
    return vuln


def to_out(db: Session, vulns: list[Vulnerability]) -> list[VulnerabilityOut]:
    hosts, ports, evidence, findings = repo.display_info(db, vulns)
    out = []
    for v in vulns:
        host, port = hosts.get(v.host_id), ports.get(v.port_id) if v.port_id else None
        data = VulnerabilityOut.model_validate(v)
        data.host_name = host.name if host else ""
        data.host_ip_address = host.ip_address if host else None
        data.port_number = port.number if port else None
        data.port_protocol = port.protocol if port else None
        data.evidence_count = evidence.get(v.id, 0)
        data.finding_count = findings.get(v.id, 0)
        out.append(data)
    return out


def _label(v: Vulnerability) -> str:
    return v.title


def list_vulnerabilities(
    db: Session,
    ctx: ProjectContext,
    page: PageParams,
    *,
    q: str | None,
    severity: Severity | None,
    status: VulnerabilityStatus | None,
    active: bool,
    host_id: uuid.UUID | None,
    port_id: uuid.UUID | None,
    cve: str | None,
    sort: repo.Sort,
) -> Page[VulnerabilityOut]:
    rows, total = repo.search(
        db,
        ctx.project.id,
        page,
        q=q,
        severity=severity,
        status=status,
        active=active,
        host_id=host_id,
        port_id=port_id,
        cve=cve,
        sort=sort,
    )
    return Page[VulnerabilityOut](
        items=to_out(db, rows), total=total, limit=page.limit, offset=page.offset
    )


def detail(db: Session, ctx: ProjectContext, vuln_id: uuid.UUID) -> VulnerabilityOut:
    return to_out(db, [get_vulnerability(db, ctx, vuln_id)])[0]


def create_vulnerability(
    db: Session, ctx: ProjectContext, data: VulnerabilityCreate
) -> VulnerabilityOut:
    resolve_asset(db, ctx, data.host_id, data.port_id)
    values = data.model_dump(exclude={"discovered_at", "references"})
    vuln = Vulnerability(
        **values,
        references=_clean_refs(data.references),
        discovered_at=data.discovered_at or utcnow(),
        project_id=ctx.project.id,
        created_by=ctx.user.id,
    )
    db.add(vuln)
    db.flush()
    activity.record(
        db,
        project_id=ctx.project.id,
        user_id=ctx.user.id,
        entity_type="vulnerability",
        entity_id=vuln.id,
        action="created",
        summary=_label(vuln),
        changes={"severity": [None, vuln.severity.value]},
    )
    return to_out(db, [vuln])[0]


def update_vulnerability(
    db: Session, ctx: ProjectContext, vuln_id: uuid.UUID, data: VulnerabilityUpdate
) -> VulnerabilityOut:
    vuln = get_vulnerability(db, ctx, vuln_id)
    fields = data.model_dump(exclude_unset=True)
    # Non-nullable columns cannot be cleared by sending null.
    for key in ("title", "severity", "status", "host_id", "description", "remediation"):
        if key in fields and fields[key] is None:
            del fields[key]
    if "discovered_at" in fields and fields["discovered_at"] is None:
        del fields["discovered_at"]
    if "references" in fields:
        fields["references"] = _clean_refs(fields["references"] or [])

    host_id = fields.get("host_id", vuln.host_id)
    port_id = fields.get("port_id", vuln.port_id)
    if host_id != vuln.host_id and "port_id" not in fields:
        port_id = None  # moving to another host drops the old port
        fields["port_id"] = None
    if host_id != vuln.host_id or "port_id" in fields:
        resolve_asset(db, ctx, host_id, port_id)

    old = _flat(vuln)
    for key, value in fields.items():
        setattr(vuln, key, value)
    db.flush()
    changes = activity.diff(old, _flat(vuln))
    if changes:
        activity.record(
            db,
            project_id=ctx.project.id,
            user_id=ctx.user.id,
            entity_type="vulnerability",
            entity_id=vuln.id,
            action="updated",
            summary=_label(vuln),
            changes=changes,
        )
    return to_out(db, [vuln])[0]


def delete_vulnerability(
    db: Session, ctx: ProjectContext, settings: Settings, vuln_id: uuid.UUID
) -> None:
    vuln = get_vulnerability(db, ctx, vuln_id)
    evidence_service.purge_for_parent(db, ctx, settings, ("vulnerability", vuln.id))
    activity.record(
        db,
        project_id=ctx.project.id,
        user_id=ctx.user.id,
        entity_type="vulnerability",
        entity_id=vuln.id,
        action="deleted",
        summary=_label(vuln),
    )
    db.delete(vuln)  # finding links, evidence and notes cascade
