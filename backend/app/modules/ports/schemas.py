from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from app.shared.enums import ObservationSource, PortProtocol, PortState
from app.shared.validators import normalize_cve

Short = Annotated[str, StringConstraints(strip_whitespace=True, max_length=128)]
Reference = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2048)]

Cve = Annotated[str, AfterValidator(normalize_cve)]

MAX_REFERENCES = 50
MAX_CVES = 100


class ServiceIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=128)]
    product: Short | None = None
    version: Short | None = None
    banner: str | None = Field(default=None, max_length=10_000)
    extra_info: str = Field(default="", max_length=10_000)
    config_observations: str = Field(default="", max_length=10_000)
    references: list[Reference] = Field(default_factory=list, max_length=MAX_REFERENCES)
    cves: list[Cve] = Field(default_factory=list, max_length=MAX_CVES)
    is_outdated: bool = False
    is_misconfigured: bool = False


class PortCreate(BaseModel):
    number: int = Field(ge=1, le=65535)
    protocol: PortProtocol = PortProtocol.TCP
    state: PortState = PortState.UNKNOWN
    service: ServiceIn | None = None


class PortUpdate(BaseModel):
    """Omitted fields are kept. ``service: null`` removes the service; an object replaces it."""

    state: PortState | None = None
    service: ServiceIn | None = None


class ServiceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    port_id: uuid.UUID
    name: str
    product: str | None
    version: str | None
    banner: str | None
    extra_info: str
    config_observations: str
    references: list[str]
    cves: list[str]
    is_outdated: bool
    is_misconfigured: bool
    created_at: datetime
    updated_at: datetime


class PortOut(BaseModel):
    id: uuid.UUID
    host_id: uuid.UUID
    number: int
    protocol: PortProtocol
    state: PortState
    first_seen_at: datetime
    last_seen_at: datetime
    created_at: datetime
    updated_at: datetime
    service: ServiceOut | None = None


class ProjectPortOut(PortOut):
    """A port together with the host it belongs to (project-wide listing)."""

    host_name: str
    host_ip_address: str | None
    host_hostname: str | None


class ObservationOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    observed_at: datetime
    number: int
    protocol: PortProtocol
    state: PortState
    service_name: str | None
    service_product: str | None
    service_version: str | None
    banner: str | None
    source: ObservationSource
    user_id: uuid.UUID | None
