from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator

#: Translated by the UI; anything else is shown as typed (custom categories).
BUILTIN_CATEGORIES = (
    "reconnaissance",
    "enumeration",
    "scanning",
    "vulnerability_assessment",
    "exploitation",
    "privilege_escalation",
    "lateral_movement",
    "post_exploitation",
    "credential_discovery",
    "persistence",
    "remediation",
    "other",
)

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)]
Category = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=64)]
Tool = Annotated[str, StringConstraints(strip_whitespace=True, max_length=128)]
Description = Annotated[str, StringConstraints(max_length=50_000)]
Command = Annotated[str, StringConstraints(max_length=20_000)]
Output = Annotated[str, StringConstraints(max_length=200_000)]

MAX_TAGS = 20


def normalize_tags(value: list[str] | None) -> list[str]:
    """Trim, drop empties and case-insensitive duplicates, keep the first spelling."""
    seen: set[str] = set()
    out: list[str] = []
    for raw in value or []:
        tag = " ".join(str(raw).split())
        if not tag:
            continue
        if len(tag) > 40:
            raise ValueError("tag.too_long")
        if tag.casefold() not in seen:
            seen.add(tag.casefold())
            out.append(tag)
    if len(out) > MAX_TAGS:
        raise ValueError("tag.too_many")
    return out


def as_aware(value: datetime | None) -> datetime | None:
    """The database refuses naive datetimes; treat a missing offset as UTC."""
    if value is not None and value.tzinfo is None:
        return value.replace(tzinfo=UTC)
    return value


class _Fields(BaseModel):
    @field_validator("tags", check_fields=False)
    @classmethod
    def _tags(cls, v: list[str] | None) -> list[str] | None:
        return None if v is None else normalize_tags(v)

    @field_validator("occurred_at", check_fields=False)
    @classmethod
    def _aware(cls, v: datetime | None) -> datetime | None:
        return as_aware(v)


class JournalCreate(_Fields):
    title: Title
    description: Description = ""
    occurred_at: datetime | None = None
    category: Category = "other"
    tool: Tool | None = None
    command: Command | None = None
    output: Output | None = None
    findings: Description = ""
    tags: list[str] = []
    in_report: bool = True
    host_id: uuid.UUID | None = None
    port_id: uuid.UUID | None = None
    vulnerability_id: uuid.UUID | None = None
    finding_id: uuid.UUID | None = None
    credential_id: uuid.UUID | None = None


class JournalUpdate(_Fields):
    """PATCH: only the fields that are sent change."""

    title: Title | None = None
    description: Description | None = None
    occurred_at: datetime | None = None
    category: Category | None = None
    tool: Tool | None = None
    command: Command | None = None
    output: Output | None = None
    findings: Description | None = None
    tags: list[str] | None = None
    in_report: bool | None = None
    host_id: uuid.UUID | None = None
    port_id: uuid.UUID | None = None
    vulnerability_id: uuid.UUID | None = None
    finding_id: uuid.UUID | None = None
    credential_id: uuid.UUID | None = None


class JournalAttachmentOut(BaseModel):
    id: uuid.UUID
    original_filename: str
    mime_type: str
    size_bytes: int
    previewable: bool = False


class JournalOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    author_id: uuid.UUID | None
    author_name: str | None = None
    title: str
    description: str
    occurred_at: datetime
    category: str
    tool: str | None
    command: str | None
    output: str | None
    findings: str
    tags: list[str]
    in_report: bool = True
    target_label: str | None
    port_label: str | None
    host_id: uuid.UUID | None
    port_id: uuid.UUID | None
    service_id: uuid.UUID | None
    vulnerability_id: uuid.UUID | None
    finding_id: uuid.UUID | None
    credential_id: uuid.UUID | None
    attachments: list[JournalAttachmentOut] = []
    created_at: datetime
    updated_at: datetime


class CategoriesOut(BaseModel):
    builtin: list[str]
    custom: list[str]
