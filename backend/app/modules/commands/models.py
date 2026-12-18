"""Reusable commands. They are documented and copied, never executed by VIGIL."""

from __future__ import annotations

import uuid

from sqlalchemy import JSON, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.shared.models import TimestampMixin, UUIDPrimaryKeyMixin


class SavedCommand(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "saved_commands"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    tool: Mapped[str | None] = mapped_column(String(128))
    syntax: Mapped[str] = mapped_column(Text, nullable=False)
    #: [{"name": "TARGET", "description": "...", "default": "10.0.0.1"}]
    parameters: Mapped[list[dict[str, str]]] = mapped_column(JSON, default=list, nullable=False)
    expected_output: Mapped[str] = mapped_column(Text, default="", nullable=False)
    category: Mapped[str | None] = mapped_column(String(64))
    tags: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
