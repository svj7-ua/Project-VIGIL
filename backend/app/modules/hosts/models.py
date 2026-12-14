"""Hosts (concrete assets) and project-scoped tags."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import CheckConstraint, Column, ForeignKey, Index, String, Table, func, text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, UTCDateTime, utcnow
from app.shared.enums import HostStatus
from app.shared.models import TimestampMixin, UUIDPrimaryKeyMixin, enum_column


class Host(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """A discovered asset.

    ``target_id`` links it to the scope entry it was found through; ``parent_host_id``
    models asset hierarchies (e.g. VM on a hypervisor, vhost behind a load balancer).
    That both belong to the same project is enforced by the service layer.
    """

    __tablename__ = "hosts"
    __table_args__ = (
        CheckConstraint(
            "(ip_address IS NOT NULL AND length(ip_address) > 0) "
            "OR (hostname IS NOT NULL AND length(hostname) > 0)",
            name="has_address_or_hostname",
        ),
        CheckConstraint("parent_host_id IS NULL OR parent_host_id <> id", name="not_own_parent"),
        Index(None, "project_id", "ip_address"),
        Index(None, "project_id", "hostname"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    target_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("targets.id", ondelete="SET NULL"), index=True
    )
    parent_host_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("hosts.id", ondelete="SET NULL"), index=True
    )
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    ip_address: Mapped[str | None] = mapped_column(String(45))
    hostname: Mapped[str | None] = mapped_column(String(255))
    os_name: Mapped[str | None] = mapped_column(String(128))
    os_version: Mapped[str | None] = mapped_column(String(128))
    status: Mapped[HostStatus] = mapped_column(
        enum_column(HostStatus, "host_status"), default=HostStatus.UNKNOWN, nullable=False
    )
    first_seen_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)


class Tag(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "tags"
    __table_args__ = (
        # Case-insensitive: "Web" and "web" are the same tag.
        Index("uq_tags_project_id_name_lower", "project_id", func.lower(text("name")), unique=True),
        CheckConstraint("color IS NULL OR length(color) = 7", name="color_format"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(64), nullable=False)
    color: Mapped[str | None] = mapped_column(String(7))  # "#RRGGBB"


host_tags = Table(
    "host_tags",
    Base.metadata,
    Column("host_id", ForeignKey("hosts.id", ondelete="CASCADE"), primary_key=True),
    Column("tag_id", ForeignKey("tags.id", ondelete="CASCADE"), primary_key=True, index=True),
)
