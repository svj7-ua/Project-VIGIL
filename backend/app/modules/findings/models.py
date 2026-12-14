"""Findings, evidence and file attachments."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    CheckConstraint,
    Column,
    ForeignKey,
    Index,
    Integer,
    String,
    Table,
    Text,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, UTCDateTime, utcnow
from app.shared.enums import EvidenceKind, FindingStatus, Severity
from app.shared.models import TimestampMixin, UUIDPrimaryKeyMixin, enum_column


class Finding(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "findings"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    technical_details: Mapped[str] = mapped_column(Text, default="", nullable=False)
    impact: Mapped[str] = mapped_column(Text, default="", nullable=False)
    severity: Mapped[Severity] = mapped_column(
        enum_column(Severity, "finding_severity"), nullable=False
    )
    status: Mapped[FindingStatus] = mapped_column(
        enum_column(FindingStatus, "finding_status"),
        default=FindingStatus.DRAFT,
        nullable=False,
    )
    reproduction_steps: Mapped[str] = mapped_column(Text, default="", nullable=False)
    remediation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    references: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )


class FindingAsset(UUIDPrimaryKeyMixin, Base):
    """An asset affected by a finding: a whole host (``port_id`` NULL) or one of its ports.

    A finding may list several ports of the same host, so uniqueness is split in two
    partial indexes. ``port_id`` cascades: deleting the port removes that row instead of
    silently widening it to "the whole host".
    """

    __tablename__ = "finding_assets"
    __table_args__ = (
        Index(
            "uq_finding_assets_host",
            "finding_id",
            "host_id",
            unique=True,
            sqlite_where=text("port_id IS NULL"),
            postgresql_where=text("port_id IS NULL"),
        ),
        Index(
            "uq_finding_assets_port",
            "finding_id",
            "port_id",
            unique=True,
            sqlite_where=text("port_id IS NOT NULL"),
            postgresql_where=text("port_id IS NOT NULL"),
        ),
    )

    finding_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("findings.id", ondelete="CASCADE"), nullable=False
    )
    host_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hosts.id", ondelete="CASCADE"), index=True, nullable=False
    )
    port_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("ports.id", ondelete="CASCADE"), index=True
    )


finding_vulnerabilities = Table(
    "finding_vulnerabilities",
    Base.metadata,
    Column("finding_id", ForeignKey("findings.id", ondelete="CASCADE"), primary_key=True),
    Column(
        "vulnerability_id",
        ForeignKey("vulnerabilities.id", ondelete="CASCADE"),
        primary_key=True,
        index=True,
    ),
)


class Attachment(UUIDPrimaryKeyMixin, Base):
    """Metadata of an uploaded file. The bytes live on disk under a random ``storage_key``;
    the original filename is never used as a path."""

    __tablename__ = "attachments"
    __table_args__ = (
        CheckConstraint("size_bytes >= 0", name="size_non_negative"),
        CheckConstraint("length(sha256) = 64", name="sha256_length"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    storage_key: Mapped[str] = mapped_column(String(64), unique=True, nullable=False)
    original_filename: Mapped[str] = mapped_column(String(255), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(127), nullable=False)
    size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256: Mapped[str] = mapped_column(String(64), nullable=False)
    uploaded_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)


class Evidence(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Evidence for a finding or a vulnerability (exactly one of the two)."""

    __tablename__ = "evidence"
    __table_args__ = (
        CheckConstraint(
            "(finding_id IS NOT NULL) <> (vulnerability_id IS NOT NULL)",
            name="exactly_one_parent",
        ),
        CheckConstraint(
            "(kind = 'text' AND content IS NOT NULL AND attachment_id IS NULL) "
            "OR (kind <> 'text' AND attachment_id IS NOT NULL AND content IS NULL)",
            name="kind_matches_payload",
        ),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    finding_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("findings.id", ondelete="CASCADE"), index=True
    )
    vulnerability_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("vulnerabilities.id", ondelete="CASCADE"), index=True
    )
    kind: Mapped[EvidenceKind] = mapped_column(
        enum_column(EvidenceKind, "evidence_kind"), nullable=False
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    content: Mapped[str | None] = mapped_column(Text)
    attachment_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("attachments.id", ondelete="RESTRICT")
    )
