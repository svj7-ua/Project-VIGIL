"""Notes attached to a project or to one specific asset."""

from __future__ import annotations

import uuid

from sqlalchemy import CheckConstraint, ForeignKey, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base
from app.shared.models import TimestampMixin, UUIDPrimaryKeyMixin


class Note(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Real foreign keys (not a polymorphic type/id pair) keep referential integrity.
    At most one target is set; none means a project-level note."""

    __tablename__ = "notes"
    __table_args__ = (
        CheckConstraint(
            # CASE (not boolean + boolean) so the constraint is valid on PostgreSQL too.
            "(CASE WHEN host_id IS NOT NULL THEN 1 ELSE 0 END) "
            "+ (CASE WHEN port_id IS NOT NULL THEN 1 ELSE 0 END) "
            "+ (CASE WHEN service_id IS NOT NULL THEN 1 ELSE 0 END) "
            "+ (CASE WHEN vulnerability_id IS NOT NULL THEN 1 ELSE 0 END) "
            "+ (CASE WHEN finding_id IS NOT NULL THEN 1 ELSE 0 END) <= 1",
            name="at_most_one_target",
        ),
    )

    project_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("projects.id", ondelete="CASCADE"), index=True, nullable=False
    )
    author_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL")
    )
    body: Mapped[str] = mapped_column(Text, nullable=False)
    host_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("hosts.id", ondelete="CASCADE"), index=True
    )
    port_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("ports.id", ondelete="CASCADE"), index=True
    )
    service_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("services.id", ondelete="CASCADE"), index=True
    )
    vulnerability_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("vulnerabilities.id", ondelete="CASCADE"), index=True
    )
    finding_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("findings.id", ondelete="CASCADE"), index=True
    )
