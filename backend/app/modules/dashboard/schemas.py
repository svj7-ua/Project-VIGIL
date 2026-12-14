from __future__ import annotations

import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel

from app.modules.activity.schemas import ActivityOut


class Counts(BaseModel):
    targets: int
    hosts: int
    hosts_up: int
    open_ports: int
    services: int
    vulnerabilities: int  # active ones (not remediated, not false positive)
    findings: int
    evidence: int


class NamedCount(BaseModel):
    key: str
    count: int


class RecentAsset(BaseModel):
    kind: Literal["host", "port"]
    id: uuid.UUID
    host_id: uuid.UUID
    label: str  # host name, or "host:port/proto"
    detail: str | None = None  # service name for ports, IP address for hosts
    first_seen_at: datetime


class DashboardOut(BaseModel):
    counts: Counts
    vulnerabilities_by_severity: list[NamedCount]  # active vulnerabilities, critical → info
    vulnerabilities_by_status: list[NamedCount]
    findings_by_status: list[NamedCount]
    top_services: list[NamedCount]
    recent_assets: list[RecentAsset]
    recent_activity: list[ActivityOut]
