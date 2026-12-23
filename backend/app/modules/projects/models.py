"""Projects (assessments) and their members."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, CheckConstraint, Date, ForeignKey, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, UTCDateTime, utcnow
from app.shared.enums import ProjectRole, ProjectStatus
from app.shared.models import TimestampMixin, UUIDPrimaryKeyMixin, enum_column


class Project(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    __tablename__ = "projects"
    __table_args__ = (
        CheckConstraint("end_date IS NULL OR end_date >= start_date", name="end_after_start"),
    )

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    client: Mapped[str | None] = mapped_column(String(200))
    start_date: Mapped[date] = mapped_column(Date, nullable=False)
    end_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[ProjectStatus] = mapped_column(
        enum_column(ProjectStatus, "project_status"),
        default=ProjectStatus.PLANNING,
        index=True,
        nullable=False,
    )
    #: Where an archived project came from, so un-archiving puts it back there.
    status_before_archive: Mapped[str | None] = mapped_column(String(32))
    general_notes: Mapped[str] = mapped_column(Text, default="", nullable=False)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    # CTF / lab machine mode (learning): what the walkthrough report header shows.
    is_ctf: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    ctf_platform: Mapped[str | None] = mapped_column(String(64))
    ctf_difficulty: Mapped[str | None] = mapped_column(String(16))
    ctf_os: Mapped[str | None] = mapped_column(String(32))
    ctf_author: Mapped[str | None] = mapped_column(String(200))
    synopsis: Mapped[str] = mapped_column(Text, default="", nullable=False)
    #: One skill per line.
    skills_required: Mapped[str] = mapped_column(Text, default="", nullable=False)
    skills_learned: Mapped[str] = mapped_column(Text, default="", nullable=False)


class ProjectMember(Base):
    """Access control list. Phase 2 only uses ``owner``; the table prepares multi-user."""

    __tablename__ = "project_members"

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), primary_key=True
    )
    user_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("users.id", ondelete="CASCADE"), primary_key=True, index=True
    )
    role: Mapped[ProjectRole] = mapped_column(
        enum_column(ProjectRole, "project_role"), nullable=False
    )
    created_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
