"""Ports, their observation history and the service running on each port."""

from __future__ import annotations

import uuid
from datetime import datetime

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    ForeignKey,
    Index,
    Integer,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.core.database import Base, UTCDateTime, utcnow
from app.shared.enums import ObservationSource, PortProtocol, PortState
from app.shared.models import TimestampMixin, UUIDPrimaryKeyMixin, enum_column


class Port(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Current state of a port. Past states live in :class:`PortObservation`."""

    __tablename__ = "ports"
    __table_args__ = (
        UniqueConstraint("host_id", "number", "protocol"),
        CheckConstraint("number BETWEEN 1 AND 65535", name="valid_number"),
    )

    host_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hosts.id", ondelete="CASCADE"), index=True, nullable=False
    )
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    protocol: Mapped[PortProtocol] = mapped_column(
        enum_column(PortProtocol, "port_protocol"), nullable=False
    )
    state: Mapped[PortState] = mapped_column(
        enum_column(PortState, "port_state"), default=PortState.UNKNOWN, nullable=False
    )
    first_seen_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    last_seen_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)


class PortObservation(UUIDPrimaryKeyMixin, Base):
    """Immutable snapshot appended whenever a port is observed or updated.

    The identity of the port (``host_id``, ``number``, ``protocol``) is copied into the
    row, so the history stays readable after the live ``ports`` row is deleted
    (``port_id`` becomes NULL). Deleting the *host* removes its history with it.
    """

    __tablename__ = "port_observations"
    __table_args__ = (
        Index(None, "port_id", "observed_at"),
        Index(None, "host_id", "number", "protocol", "observed_at"),
        CheckConstraint("number BETWEEN 1 AND 65535", name="valid_number"),
    )

    port_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("ports.id", ondelete="SET NULL"))
    host_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("hosts.id", ondelete="CASCADE"), nullable=False
    )
    number: Mapped[int] = mapped_column(Integer, nullable=False)
    protocol: Mapped[PortProtocol] = mapped_column(
        enum_column(PortProtocol, "observation_port_protocol"), nullable=False
    )
    observed_at: Mapped[datetime] = mapped_column(UTCDateTime, default=utcnow, nullable=False)
    state: Mapped[PortState] = mapped_column(
        enum_column(PortState, "observation_port_state"), nullable=False
    )
    service_name: Mapped[str | None] = mapped_column(String(128))
    service_product: Mapped[str | None] = mapped_column(String(128))
    service_version: Mapped[str | None] = mapped_column(String(128))
    banner: Mapped[str | None] = mapped_column(Text)
    source: Mapped[ObservationSource] = mapped_column(
        enum_column(ObservationSource, "observation_source"),
        default=ObservationSource.MANUAL,
        nullable=False,
    )
    user_id: Mapped[uuid.UUID | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"))


class Service(UUIDPrimaryKeyMixin, TimestampMixin, Base):
    """Service currently identified on a port (1:1). Its host is derived from the port."""

    __tablename__ = "services"

    port_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("ports.id", ondelete="CASCADE"), unique=True, nullable=False
    )
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    product: Mapped[str | None] = mapped_column(String(128))
    version: Mapped[str | None] = mapped_column(String(128))
    banner: Mapped[str | None] = mapped_column(Text)
    extra_info: Mapped[str] = mapped_column(Text, default="", nullable=False)
    config_observations: Mapped[str] = mapped_column(Text, default="", nullable=False)
    references: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    #: CVE ids known for this service version (e.g. vsftpd 2.3.4 -> CVE-2011-2523).
    cves: Mapped[list[str]] = mapped_column(JSON, default=list, nullable=False)
    is_outdated: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    is_misconfigured: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
