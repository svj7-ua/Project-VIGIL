from __future__ import annotations

import uuid
from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field, StringConstraints, field_validator

from app.core.security import MAX_PASSWORD_LENGTH
from app.shared.enums import Locale, Theme

Username = Annotated[str, StringConstraints(min_length=3, max_length=64, pattern=r"^[a-z0-9._-]+$")]


class SetupRequest(BaseModel):
    username: Username
    password: Annotated[str, Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)]
    display_name: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=128)] | None
    ) = None
    locale: Locale = Locale.ES_ES

    @field_validator("username", mode="before")
    @classmethod
    def _lower(cls, v: object) -> object:
        return v.strip().lower() if isinstance(v, str) else v


class LoginRequest(BaseModel):
    # No pattern here: login must not leak which usernames are well-formed.
    username: Annotated[str, Field(min_length=1, max_length=64)]
    password: Annotated[str, Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)]

    @field_validator("username", mode="before")
    @classmethod
    def _lower(cls, v: object) -> object:
        return v.strip().lower() if isinstance(v, str) else v


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    username: str
    display_name: str | None
    locale: Locale
    theme: Theme


class AuthStatus(BaseModel):
    setup_required: bool
    auth_required: bool


class ProfileUpdate(BaseModel):
    display_name: (
        Annotated[str, StringConstraints(strip_whitespace=True, max_length=128)] | None
    ) = None
    locale: Locale | None = None
    theme: Theme | None = None


class PasswordChange(BaseModel):
    current_password: Annotated[str, Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)]
    new_password: Annotated[str, Field(min_length=1, max_length=MAX_PASSWORD_LENGTH)]
