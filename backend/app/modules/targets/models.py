"""Scope targets: the authorised IPs, ranges, domains, hostnames and URLs of a project."""

from __future__ import annotations

import uuid

from sqlalchemy import Boolean, ForeignKey, String, Text, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.shared.enums import TargetType
from app.shared.models import TimestampMixin, UUIDPrimaryKeyMixin, enum_column


class Target(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "targets"
    __table_args__ = (UniqueConstraint("project_id", "type", "value"),)

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    type: Mapped[TargetType] = mapped_column(
        enum_column(TargetType, "target_type"), nullable=False
    )
    value: Mapped[str] = mapped_column(String(2048), nullable=False)
    label: Mapped[str | None] = mapped_column(String(200))
    in_scope: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
