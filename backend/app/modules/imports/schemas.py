from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel

from app.shared.enums import HostStatus


class PreviewHost(BaseModel):
    address: str
    hostname: str | None
    status: HostStatus
    os_name: str | None
    exists: bool
    host_id: uuid.UUID | None
    #: None when the project has no in-scope targets to compare with.
    in_scope: bool | None
    ports_total: int
    ports_new: int
    ports_changed: int
    ports_unchanged: int
    ports_skipped: int


class PreviewOut(BaseModel):
    scan_started_at: datetime | None
    hosts: list[PreviewHost]
    skipped_hosts: int


class ApplyOut(BaseModel):
    hosts_created: int
    hosts_updated: int
    hosts_skipped: int
    ports_created: int
    ports_updated: int
    ports_unchanged: int
