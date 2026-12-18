"""Credentials found during an assessment (typically lab machines).

Stored in plain text on purpose: the database is a local single-user file and the key would sit
next to it, so encryption would add risk without protection (see docs/SECURITY.md).
"""

from __future__ import annotations

import uuid

from sqlalchemy import Boolean, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.shared.models import TimestampMixin, UUIDPrimaryKeyMixin


class Credential(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "credentials"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    username: Mapped[str] = mapped_column(String(255), default="", nullable=False)
    secret: Mapped[str] = mapped_column(Text, default="", nullable=False)
    #: password | hash | key | token | other
    kind: Mapped[str] = mapped_column(String(16), default="password", nullable=False)
    hash_type: Mapped[str | None] = mapped_column(String(64))
    source: Mapped[str] = mapped_column(String(300), default="", nullable=False)
    notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    validated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    target_label: Mapped[str | None] = mapped_column(String(255))
    port_label: Mapped[str | None] = mapped_column(String(80))
    host_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("hosts.id", ondelete="SET NULL"), index=True
    )
    port_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("ports.id", ondelete="SET NULL"), index=True
    )
