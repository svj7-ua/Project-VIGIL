from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import AfterValidator, BaseModel, ConfigDict, Field, StringConstraints

from app.shared.enums import FindingStatus, PortProtocol, Severity, VulnerabilityStatus
from app.shared.validators import safe_reference

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
LongText = Annotated[str, StringConstraints(max_length=50_000)]
Reference = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=2048),
    AfterValidator(safe_reference),
]

MAX_REFERENCES = 50
MAX_ASSETS = 200
MAX_LINKED_VULNERABILITIES = 200


class AssetRef(BaseModel):
    """An affected asset: a whole host (``port_id`` omitted) or one of its ports."""

    host_id: uuid.UUID
    port_id: uuid.UUID | None = None


class FindingCreate(BaseModel):
    title: Title
    description: LongText = ""
    technical_details: LongText = ""
    impact: LongText = ""
    severity: Severity
    status: FindingStatus = FindingStatus.DRAFT
    reproduction_steps: LongText = ""
    remediation: LongText = ""
    references: list[Reference] = Field(default_factory=list, max_length=MAX_REFERENCES)
    assets: list[AssetRef] = Field(default_factory=list, max_length=MAX_ASSETS)
    vulnerability_ids: list[uuid.UUID] = Field(
        default_factory=list, max_length=MAX_LINKED_VULNERABILITIES
    )


class FindingUpdate(BaseModel):
    """``assets`` / ``vulnerability_ids`` replace the whole set when sent; omitted = unchanged."""

    title: Title | None = None
    description: LongText | None = None
    technical_details: LongText | None = None
    impact: LongText | None = None
    severity: Severity | None = None
    status: FindingStatus | None = None
    reproduction_steps: LongText | None = None
    remediation: LongText | None = None
    references: list[Reference] | None = Field(default=None, max_length=MAX_REFERENCES)
    assets: list[AssetRef] | None = Field(default=None, max_length=MAX_ASSETS)
    vulnerability_ids: list[uuid.UUID] | None = Field(
        default=None, max_length=MAX_LINKED_VULNERABILITIES
    )


class AssetOut(BaseModel):
    id: uuid.UUID
    host_id: uuid.UUID
    host_name: str
    host_ip_address: str | None
    port_id: uuid.UUID | None
    port_number: int | None
    port_protocol: PortProtocol | None


class VulnerabilityRef(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    title: str
    severity: Severity
    status: VulnerabilityStatus


class FindingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    title: str
    description: str
    technical_details: str
    impact: str
    severity: Severity
    status: FindingStatus
    reproduction_steps: str
    remediation: str
    references: list[str]
    created_at: datetime
    updated_at: datetime
    assets: list[AssetOut] = []
    vulnerabilities: list[VulnerabilityRef] = []
    evidence_count: int = 0
