from __future__ import annotations

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, StringConstraints

from app.shared.enums import EvidenceKind

Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=300)]
TextContent = Annotated[str, StringConstraints(min_length=1, max_length=200_000)]


class TextEvidenceCreate(BaseModel):
    title: Title
    content: TextContent


class EvidenceUpdate(BaseModel):
    title: Title | None = None
    content: TextContent | None = None  # only for text evidence


class AttachmentOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    original_filename: str
    mime_type: str
    size_bytes: int
    sha256: str
    #: Raster images verified by content can be previewed inline; everything else downloads.
    previewable: bool = False


class EvidenceOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    project_id: uuid.UUID
    finding_id: uuid.UUID | None
    vulnerability_id: uuid.UUID | None
    kind: EvidenceKind
    title: str
    content: str | None
    attachment: AttachmentOut | None = None
    created_at: datetime
    updated_at: datetime
