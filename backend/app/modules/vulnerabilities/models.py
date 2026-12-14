"""Technical vulnerabilities affecting a host (and optionally a specific port)."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import JSON, CheckConstraint, ForeignKey, Index, Numeric, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, UTCDateTime, utcnow
from app.shared.enums import Severity, VulnerabilityStatus
from app.shared.models import TimestampMixin, UUIDPrimaryKeyMixin, enum_column


class Vulnerability(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """The affected service is derived from ``port_id`` (one service per port).

    The service layer validates that ``port_id`` belongs to ``host_id`` and that the
    host belongs to ``project_id``; CVE/CWE formats are validated by the API schemas.
    """

    __tablename__ = "vulnerabilities"
    __table_args__ = (
        CheckConstraint(
            "cvss_score IS NULL OR (cvss_score >= 0 AND cvss_score <= 10)", name="cvss_range"
        ),
        Index(None, "project_id", "severity"),
        Index(None, "project_id", "status"),
        Index(None, "project_id", "discovered_at"),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), nullable=False
    )
    host_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hosts.id", ondelete="CASCADE"), index=True, nullable=False
    )
    port_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("ports.id", ondelete="SET NULL"), index=True
    )
    title: Mapped[str] = mapped_column(String(300), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    cve_id: Mapped[str | None] = mapped_column(String(32), index=True)
    cwe_id: Mapped[str | None] = mapped_column(String(16))
    # One decimal (e.g. 7.5), returned as float.
    cvss_score: Mapped[float | None] = mapped_column(Numeric(3, 1, asdecimal=False))
    cvss_vector: Mapped[str | None] = mapped_column(String(200))
    severity: Mapped[Severity] = mapped_column(
        enum_column(Severity, "vulnerability_severity"), nullable=False
    )
    status: Mapped[VulnerabilityStatus] = mapped_column(
        enum_column(VulnerabilityStatus, "vulnerability_status"),
        default=VulnerabilityStatus.OPEN,
        nullable=False,
    )
    discovered_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    remediation: Mapped[str] = mapped_column(Text, default="", nullable=False)
    references: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
