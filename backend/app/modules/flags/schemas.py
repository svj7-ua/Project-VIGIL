from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator

from app.modules.journal.schemas import as_aware

Kind = Literal["user", "root", "other"]
Name = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]
Value = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
Location = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
Method = Annotated[str, StringConstraints(max_length=20_000)]


class _Fields(BaseModel):
    @field_validator("captured_at", check_fields=False)
    @classmethod
    def _aware(cls, v: datetime | None) -> datetime | None:
        return as_aware(v)


class FlagCreate(_Fields):
    kind: Kind = "user"
    name: Name = ""
    value: Value = ""
    captured_at: datetime | None = None
    location: Location = ""
    method: Method = ""
    host_id: uuid.UUID | None = None
    journal_entry_id: uuid.UUID | None = None


class FlagUpdate(_Fields):
    kind: Kind | None = None
    name: Name | None = None
    value: Value | None = None
    captured_at: datetime | None = None
    location: Location | None = None
    method: Method | None = None
    host_id: uuid.UUID | None = None
    journal_entry_id: uuid.UUID | None = None


class FlagOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    kind: str
    name: str
    value: str
    captured_at: datetime
    location: str
    method: str
    target_label: str | None
    host_id: uuid.UUID | None
    journal_entry_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
