"""Flags captured on a CTF / lab machine: what, where and how it was found."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, UTCDateTime, utcnow
from app.shared.models import TimestampMixin, UUIDPrimaryKeyMixin


class CtfFlag(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "ctf_flags"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    #: user | root | other
    kind: Mapped[str] = mapped_column(String(16), default="user", nullable=False)
    #: Display name, e.g. "user.txt".
    name: Mapped[str] = mapped_column(String(120), default="", nullable=False)
    value: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    captured_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    #: Where it was: a path, a URL, a database table...
    location: Mapped[str] = mapped_column(String(500), default="", nullable=False)
    #: How it was reached (Markdown).
    method: Mapped[str] = mapped_column(Text, default="", nullable=False)
    target_label: Mapped[str | None] = mapped_column(String(255))
    host_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("hosts.id", ondelete="SET NULL"), index=True
    )
    journal_entry_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("journal_entries.id", ondelete="SET NULL"), index=True
    )
