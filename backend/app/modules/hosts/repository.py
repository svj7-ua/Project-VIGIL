from __future__ import annotations

import uuid
from collections import defaultdict

from sqlalchemy import case, delete, func, insert, select
from sqlalchemy.orm import Session

from app.modules.hosts.models import Host, Tag, host_tags
from app.modules.ports.models import Port
from app.shared.enums import HostStatus, PortState
from app.shared.pagination import PageParams
from app.shared.persistence import escape_like


def get(db: Session, project_id: uuid.UUID, host_id: uuid.UUID) -> Host | None:
    return db.scalar(select(Host).where(Host.id == host_id, Host.project_id == project_id))


def find_duplicate(
    db: Session,
    project_id: uuid.UUID,
    ip_address: str | None,
    hostname: str | None,
    *,
    exclude_id: uuid.UUID | None = None,
) -> Host | None:
    """A host with the same address *and* the same hostname (vhosts may share an IP)."""
    stmt = select(Host).where(Host.project_id == project_id)
    stmt = stmt.where(
        Host.ip_address.is_(None) if ip_address is None else Host.ip_address == ip_address
    )
    stmt = stmt.where(Host.hostname.is_(None) if hostname is None else Host.hostname == hostname)
    if exclude_id is not None:
        stmt = stmt.where(Host.id != exclude_id)
    return db.scalar(stmt)


def search(
    db: Session,
    project_id: uuid.UUID,
    page: PageParams,
    *,
    q: str | None = None,
    status: HostStatus | None = None,
    tag: str | None = None,
    target_id: uuid.UUID | None = None,
    parent_host_id: uuid.UUID | None = None,
) -> tuple[list[Host], int]:
    stmt = select(Host).where(Host.project_id == project_id)
    if q:
        like = f"%{escape_like(q)}%"
        stmt = stmt.where(
            Host.name.ilike(like, escape="\\")
            | Host.ip_address.ilike(like, escape="\\")
            | Host.hostname.ilike(like, escape="\\")
        )
    if status is not None:
        stmt = stmt.where(Host.status == status)
    if target_id is not None:
        stmt = stmt.where(Host.target_id == target_id)
    if parent_host_id is not None:
        stmt = stmt.where(Host.parent_host_id == parent_host_id)
    if tag:
        stmt = stmt.where(
            Host.id.in_(
                select(host_tags.c.host_id)
                .join(Tag, Tag.id == host_tags.c.tag_id)
                .where(Tag.project_id == project_id, func.lower(Tag.name) == tag.lower())
            )
        )
    total = db.scalar(select(func.count()).select_from(stmt.subquery())) or 0
    rows = db.scalars(
        stmt.order_by(Host.last_seen_at.desc(), Host.name).limit(page.limit).offset(page.offset)
    ).all()
    return list(rows), total


def ancestors_include(db: Session, start_id: uuid.UUID | None, host_id: uuid.UUID) -> bool:
    """True if ``host_id`` is ``start_id`` or one of its ancestors (used to detect cycles)."""
    seen: set[uuid.UUID] = set()
    current = start_id
    while current is not None and current not in seen:
        if current == host_id:
            return True
        seen.add(current)
        current = db.scalar(select(Host.parent_host_id).where(Host.id == current))
    return False


# --- tags ---------------------------------------------------------------------------------


def list_tags(db: Session, project_id: uuid.UUID) -> list[Tag]:
    return list(
        db.scalars(select(Tag).where(Tag.project_id == project_id).order_by(func.lower(Tag.name)))
    )


def get_or_create_tags(db: Session, project_id: uuid.UUID, names: list[str]) -> list[Tag]:
    """Resolve names case-insensitively, creating the missing ones."""
    if not names:
        return []
    existing = {
        t.name.lower(): t
        for t in db.scalars(
            select(Tag).where(
                Tag.project_id == project_id, func.lower(Tag.name).in_([n.lower() for n in names])
            )
        )
    }
    result: list[Tag] = []
    for name in names:
        tag = existing.get(name.lower())
        if tag is None:
            tag = Tag(project_id=project_id, name=name)
            db.add(tag)
            existing[name.lower()] = tag
        result.append(tag)
    db.flush()
    return result


def set_host_tags(db: Session, host_id: uuid.UUID, tags: list[Tag]) -> None:
    db.execute(delete(host_tags).where(host_tags.c.host_id == host_id))
    if tags:
        db.execute(insert(host_tags), [{"host_id": host_id, "tag_id": t.id} for t in tags])


def tags_for_hosts(db: Session, host_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[str]]:
    out: dict[uuid.UUID, list[str]] = defaultdict(list)
    if not host_ids:
        return out
    rows = db.execute(
        select(host_tags.c.host_id, Tag.name)
        .join(Tag, Tag.id == host_tags.c.tag_id)
        .where(host_tags.c.host_id.in_(host_ids))
        .order_by(func.lower(Tag.name))
    )
    for host_id, name in rows:
        out[host_id].append(name)
    return out


def port_counts(db: Session, host_ids: list[uuid.UUID]) -> dict[uuid.UUID, tuple[int, int]]:
    """``{host_id: (total ports, open ports)}``."""
    if not host_ids:
        return {}
    rows = db.execute(
        select(
            Port.host_id,
            func.count(),
            func.sum(case((Port.state == PortState.OPEN, 1), else_=0)),
        )
        .where(Port.host_id.in_(host_ids))
        .group_by(Port.host_id)
    )
    return {host_id: (int(total), int(opened or 0)) for host_id, total, opened in rows}
