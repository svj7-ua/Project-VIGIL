from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, StringConstraints

Kind = Literal["password", "hash", "key", "token", "other"]
Username = Annotated[str, StringConstraints(strip_whitespace=True, max_length=255)]
Secret = Annotated[str, StringConstraints(max_length=20_000)]
HashType = Annotated[str, StringConstraints(strip_whitespace=True, max_length=64)]
Source = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]
Notes = Annotated[str, StringConstraints(max_length=20_000)]


class CredentialCreate(BaseModel):
    username: Username = ""
    secret: Secret = ""
    kind: Kind = "password"
    hash_type: HashType | None = None
    source: Source = ""
    notes: Notes = ""
    validated: bool = False
    host_id: uuid.UUID | None = None
    port_id: uuid.UUID | None = None


class CredentialUpdate(BaseModel):
    username: Username | None = None
    secret: Secret | None = None
    kind: Kind | None = None
    hash_type: HashType | None = None
    source: Source | None = None
    notes: Notes | None = None
    validated: bool | None = None
    host_id: uuid.UUID | None = None
    port_id: uuid.UUID | None = None


class CredentialOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    username: str
    secret: str
    kind: str
    hash_type: str | None
    source: str
    notes: str
    validated: bool
    target_label: str | None
    port_label: str | None
    host_id: uuid.UUID | None
    port_id: uuid.UUID | None
    created_at: datetime
    updated_at: datetime
