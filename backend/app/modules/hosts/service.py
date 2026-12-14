from __future__ import annotations

import re
import uuid

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.database import utcnow
from app.core.errors import ConflictError, NotFoundError, ValidationFailedError
from app.modules.activity import service as activity
from app.modules.evidence import service as evidence_service
from app.modules.hosts import repository as repo
from app.modules.hosts.models import Host
from app.modules.hosts.schemas import HostCreate, HostOut, HostUpdate, TagOut
from app.modules.projects.service import ProjectContext
from app.modules.targets import repository as targets_repo
from app.modules.vulnerabilities.models import Vulnerability
from app.shared.enums import HostStatus
from app.shared.pagination import Page, PageParams
from app.shared.validators import normalize_hostname, normalize_ip

_UPDATABLE = (
    "name",
    "ip_address",
    "hostname",
    "os_name",
    "os_version",
    "status",
    "target_id",
    "parent_host_id",
)
_NOT_NULL = ("name", "status")
_WS = re.compile(r"\s+")


def _validated_address(
    ip_address: str | None, hostname: str | None
) -> tuple[str | None, str | None]:
    """Normalise both fields; at least one must be present."""
    try:
        ip = normalize_ip(ip_address) if ip_address else None
        host = normalize_hostname(hostname) if hostname else None
    except ValueError as exc:
        raise ValidationFailedError(str(exc)) from exc
    if ip is None and host is None:
        raise ValidationFailedError("host.address_required")
    return ip, host


def _clean_tags(names: list[str]) -> list[str]:
    """Collapse whitespace and drop case-insensitive duplicates, keeping the first spelling."""
    seen: dict[str, str] = {}
    for name in names:
        cleaned = _WS.sub(" ", name).strip()
        if cleaned:
            seen.setdefault(cleaned.lower(), cleaned)
    return list(seen.values())


def _check_target(db: Session, ctx: ProjectContext, target_id: uuid.UUID | None) -> None:
    if target_id is not None and targets_repo.get(db, ctx.project.id, target_id) is None:
        raise ValidationFailedError("host.target_not_in_project")


def _check_parent(
    db: Session, ctx: ProjectContext, parent_id: uuid.UUID | None, host_id: uuid.UUID | None
) -> None:
    if parent_id is None:
        return
    if repo.get(db, ctx.project.id, parent_id) is None:
        raise ValidationFailedError("host.parent_not_in_project")
    if host_id is not None and repo.ancestors_include(db, parent_id, host_id):
        raise ValidationFailedError("host.parent_cycle")  # also covers "parent is itself"


def get_host(db: Session, ctx: ProjectContext, host_id: uuid.UUID) -> Host:
    host = repo.get(db, ctx.project.id, host_id)
    if host is None:
        raise NotFoundError("host.not_found")
    return host


def to_out(db: Session, hosts: list[Host]) -> list[HostOut]:
    ids = [h.id for h in hosts]
    tags = repo.tags_for_hosts(db, ids)
    counts = repo.port_counts(db, ids)
    out = []
    for h in hosts:
        total, opened = counts.get(h.id, (0, 0))
        base = {n: getattr(h, n) for n in HostOut.model_fields if hasattr(h, n)}
        out.append(HostOut(**base, tags=tags.get(h.id, []), ports_total=total, ports_open=opened))
    return out


def list_hosts(
    db: Session,
    ctx: ProjectContext,
    page: PageParams,
    *,
    q: str | None,
    status: HostStatus | None,
    tag: str | None,
    target_id: uuid.UUID | None,
    parent_host_id: uuid.UUID | None,
) -> Page[HostOut]:
    rows, total = repo.search(
        db,
        ctx.project.id,
        page,
        q=q,
        status=status,
        tag=tag,
        target_id=target_id,
        parent_host_id=parent_host_id,
    )
    return Page[HostOut](items=to_out(db, rows), total=total, limit=page.limit, offset=page.offset)


def create_host(db: Session, ctx: ProjectContext, data: HostCreate) -> Host:
    ip, hostname = _validated_address(data.ip_address, data.hostname)
    _check_target(db, ctx, data.target_id)
    _check_parent(db, ctx, data.parent_host_id, None)
    if repo.find_duplicate(db, ctx.project.id, ip, hostname):
        raise ConflictError("host.duplicate")

    now = utcnow()
    first_seen = data.first_seen_at or now
    if first_seen.tzinfo is None:
        raise ValidationFailedError("validation.datetime_timezone_required")
    host = Host(
        project_id=ctx.project.id,
        target_id=data.target_id,
        parent_host_id=data.parent_host_id,
        name=data.name,
        ip_address=ip,
        hostname=hostname,
        os_name=data.os_name or None,
        os_version=data.os_version or None,
        status=data.status,
        first_seen_at=first_seen,
        last_seen_at=max(first_seen, now),
    )
    db.add(host)
    db.flush()
    repo.set_host_tags(
        db, host.id, repo.get_or_create_tags(db, ctx.project.id, _clean_tags(data.tags))
    )
    activity.record(
        db,
        project_id=ctx.project.id,
        user_id=ctx.user.id,
        entity_type="host",
        entity_id=host.id,
        action="created",
        summary=host.name,
    )
    return host


def update_host(db: Session, ctx: ProjectContext, host_id: uuid.UUID, data: HostUpdate) -> Host:
    host = get_host(db, ctx, host_id)
    fields = data.model_dump(exclude_unset=True)
    tags = fields.pop("tags", None)
    for required in _NOT_NULL:
        if fields.get(required, 0) is None:
            del fields[required]
    old = {k: getattr(host, k) for k in _UPDATABLE}

    if "ip_address" in fields or "hostname" in fields:
        ip, hostname = _validated_address(
            fields.get("ip_address", host.ip_address), fields.get("hostname", host.hostname)
        )
        fields["ip_address"], fields["hostname"] = ip, hostname
        if repo.find_duplicate(db, ctx.project.id, ip, hostname, exclude_id=host.id):
            raise ConflictError("host.duplicate")
    if "target_id" in fields:
        _check_target(db, ctx, fields["target_id"])
    if "parent_host_id" in fields:
        _check_parent(db, ctx, fields["parent_host_id"], host.id)
    for key in ("os_name", "os_version"):
        if key in fields:
            fields[key] = fields[key] or None

    for key, value in fields.items():
        setattr(host, key, value)
    changes = activity.diff(old, {k: getattr(host, k) for k in _UPDATABLE})

    if tags is not None:
        before = repo.tags_for_hosts(db, [host.id]).get(host.id, [])
        resolved = repo.get_or_create_tags(db, ctx.project.id, _clean_tags(tags))
        repo.set_host_tags(db, host.id, resolved)
        after = sorted(t.name for t in resolved)
        if sorted(before) != after:
            changes["tags"] = [sorted(before), after]

    if changes:
        activity.record(
            db,
            project_id=ctx.project.id,
            user_id=ctx.user.id,
            entity_type="host",
            entity_id=host.id,
            action="updated",
            summary=host.name,
            changes=changes,
        )
    db.flush()
    return host


def delete_host(db: Session, ctx: ProjectContext, settings: Settings, host_id: uuid.UUID) -> None:
    host = get_host(db, ctx, host_id)
    # The database cascades the host's vulnerabilities and their evidence rows, but not the
    # attachments or files: purge those explicitly first.
    vuln_ids = list(
        db.scalars(
            select(Vulnerability.id).where(
                Vulnerability.project_id == ctx.project.id, Vulnerability.host_id == host.id
            )
        )
    )
    evidence_service.purge_for_vulnerabilities(db, ctx, settings, vuln_ids)
    activity.record(
        db,
        project_id=ctx.project.id,
        user_id=ctx.user.id,
        entity_type="host",
        entity_id=host.id,
        action="deleted",
        summary=host.name,
    )
    db.delete(host)  # ports/services/observations cascade; child hosts keep existing (SET NULL)


def list_tags(db: Session, ctx: ProjectContext) -> list[TagOut]:
    return [TagOut.model_validate(t) for t in repo.list_tags(db, ctx.project.id)]
