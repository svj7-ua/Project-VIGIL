from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import (
    AfterValidator,
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    field_validator,
)

from app.shared.enums import PortProtocol, Severity, VulnerabilityStatus
from app.shared.validators import normalize_cve, normalize_cwe, safe_reference

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
LongText = Annotated[str, StringConstraints(max_length=50_000)]
Cve = Annotated[str, AfterValidator(normalize_cve)]
Cwe = Annotated[str, AfterValidator(normalize_cwe)]
Reference = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=2048),
    AfterValidator(safe_reference),
]
Score = Annotated[float, Field(ge=0, le=10)]

# e.g. CVSS:3.1/AV:N/AC:L/PR:N/UI:N/S:U/C:H/I:H/A:H (also v2/v4 style "AV:N/AC:L/...").
_VECTOR = r"^(CVSS:[0-9]\.[0-9]/)?[A-Za-z]{1,4}:[A-Za-z0-9]{1,4}(/[A-Za-z]{1,4}:[A-Za-z0-9]{1,4})+$"
Vector = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200, pattern=_VECTOR)]

MAX_REFERENCES = 50


def _round_score(value: float | None) -> float | None:
    return None if value is None else round(value, 1)


class VulnerabilityCreate(BaseModel):
    host_id: uuid.UUID
    port_id: uuid.UUID | None = None
    title: Title
    description: LongText = ""
    cve_id: Cve | None = None
    cwe_id: Cwe | None = None
    cvss_score: Score | None = None
    cvss_vector: Vector | None = None
    severity: Severity
    status: VulnerabilityStatus = VulnerabilityStatus.OPEN
    discovered_at: datetime | None = None
    remediation: LongText = ""
    references: list[Reference] = Field(default_factory=list, max_length=MAX_REFERENCES)

    _round = field_validator("cvss_score")(_round_score)

    @field_validator("discovered_at")
    @classmethod
    def _tz(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError("validation.datetime_timezone_required")
        return value


class VulnerabilityUpdate(BaseModel):
    host_id: uuid.UUID | None = None
    port_id: uuid.UUID | None = None  # null = affects the host as a whole
    title: Title | None = None
    description: LongText | None = None
    cve_id: Cve | None = None
    cwe_id: Cwe | None = None
    cvss_score: Score | None = None
    cvss_vector: Vector | None = None
    severity: Severity | None = None
    status: VulnerabilityStatus | None = None
    discovered_at: datetime | None = None
    remediation: LongText | None = None
    references: list[Reference] | None = Field(default=None, max_length=MAX_REFERENCES)

    _round = field_validator("cvss_score")(_round_score)

    @field_validator("discovered_at")
    @classmethod
    def _tz(cls, value: datetime | None) -> datetime | None:
        if value is not None and value.tzinfo is None:
            raise ValueError("validation.datetime_timezone_required")
        return value


class VulnerabilityOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    host_id: uuid.UUID
    port_id: uuid.UUID | None
    title: str
    description: str
    cve_id: str | None
    cwe_id: str | None
    cvss_score: float | None
    cvss_vector: str | None
    severity: Severity
    status: VulnerabilityStatus
    discovered_at: datetime
    remediation: str
    references: list[str]
    created_at: datetime
    updated_at: datetime
    # Denormalised for display (joined, not stored).
    host_name: str = ""
    host_ip_address: str | None = None
    port_number: int | None = None
    port_protocol: PortProtocol | None = None
    evidence_count: int = 0
    finding_count: int = 0
