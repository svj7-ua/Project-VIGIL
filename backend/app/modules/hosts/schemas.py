from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.shared.enums import HostStatus

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=255)]
Short = Annotated[str, StringConstraints(strip_whitespace=True, max_length=128)]
TagName = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]

MAX_TAGS_PER_HOST = 20


class HostCreate(BaseModel):
    name: Name
    ip_address: Annotated[str, StringConstraints(strip_whitespace=True, max_length=45)] | None = (
        None
    )
    hostname: Annotated[str, StringConstraints(strip_whitespace=True, max_length=255)] | None = None
    os_name: Short | None = None
    os_version: Short | None = None
    status: HostStatus = HostStatus.UNKNOWN
    target_id: uuid.UUID | None = None
    parent_host_id: uuid.UUID | None = None
    tags: list[TagName] = Field(default_factory=list, max_length=MAX_TAGS_PER_HOST)
    first_seen_at: datetime | None = None


class HostUpdate(BaseModel):
    name: Name | None = None
    ip_address: Annotated[str, StringConstraints(strip_whitespace=True, max_length=45)] | None = (
        None
    )
    hostname: Annotated[str, StringConstraints(strip_whitespace=True, max_length=255)] | None = None
    os_name: Short | None = None
    os_version: Short | None = None
    status: HostStatus | None = None
    target_id: uuid.UUID | None = None
    parent_host_id: uuid.UUID | None = None
    tags: list[TagName] | None = Field(default=None, max_length=MAX_TAGS_PER_HOST)


class HostOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    target_id: uuid.UUID | None
    parent_host_id: uuid.UUID | None
    name: str
    ip_address: str | None
    hostname: str | None
    os_name: str | None
    os_version: str | None
    status: HostStatus
    first_seen_at: datetime
    last_seen_at: datetime
    created_at: datetime
    updated_at: datetime
    tags: list[str] = []
    ports_total: int = 0
    ports_open: int = 0


class TagOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    color: str | None
