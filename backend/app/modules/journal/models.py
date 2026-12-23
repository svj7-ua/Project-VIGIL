"""User-authored pentest journal. (``activity`` is the separate, system-generated change log.)"""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import JSON, Boolean, ForeignKey, Index, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, UTCDateTime, utcnow
from app.shared.models import TimestampMixin, UUIDPrimaryKeyMixin


class JournalEntry(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """One thing the tester did.

    Links are real foreign keys that become NULL when the asset is deleted; ``target_label`` and
    ``port_label`` keep a text snapshot so the history stays readable."""

    __tablename__ = "journal_entries"
    __table_args__ = (Index("ix_journal_entries_project_occurred", "project_id", "occurred_at"),)

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    author_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))
    title: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    occurred_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    #: Built-in key (``enumeration``...) or a custom label.
    category: Mapped[str] = mapped_column(String(64), default="other", nullable=False)
    tool: Mapped[str | None] = mapped_column(String(128))
    command: Mapped[str | None] = mapped_column(Text)
    output: Mapped[str | None] = mapped_column(Text)
    findings: Mapped[str] = mapped_column(Text, default="", nullable=False)
    tags: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    #: Whether the entry appears in the walkthrough report (dead ends can be left out).
    in_report: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    target_label: Mapped[str | None] = mapped_column(String(255))
    port_label: Mapped[str | None] = mapped_column(String(80))
    host_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("hosts.id", ondelete="SET NULL"), index=True
    )
    port_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("ports.id", ondelete="SET NULL"), index=True
    )
    service_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("services.id", ondelete="SET NULL"), index=True
    )
    vulnerability_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("vulnerabilities.id", ondelete="SET NULL"), index=True
    )
    finding_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("findings.id", ondelete="SET NULL"), index=True
    )
    credential_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("credentials.id", ondelete="SET NULL"), index=True
    )


class JournalAttachment(UUIDPrimaryKeyMixin, Base):
    """A file (screenshot, pcap...) attached to an entry; the file itself is an ``Attachment``."""

    __tablename__ = "journal_attachments"

    entry_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("journal_entries.id", ondelete="CASCADE"), index=True, nullable=False
    )
    attachment_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("attachments.id", ondelete="RESTRICT"), unique=True, nullable=False
    )
