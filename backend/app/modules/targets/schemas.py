from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints

from app.shared.enums import TargetType

Value = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=2048)]
Label = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]


class TargetCreate(BaseModel):
    type: TargetType
    value: Value
    label: Label | None = None
    in_scope: bool = True
    description: str = Field(default="", max_length=10_000)


class TargetUpdate(BaseModel):
    type: TargetType | None = None
    value: Value | None = None
    label: Label | None = None
    in_scope: bool | None = None
    description: str | None = Field(default=None, max_length=10_000)


class TargetOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    type: TargetType
    value: str
    label: str | None
    in_scope: bool
    description: str
    created_at: datetime
    updated_at: datetime
