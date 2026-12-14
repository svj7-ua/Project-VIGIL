"""Application settings.

Values come from environment variables prefixed with ``VIGIL_`` or from a ``.env`` file.
The secret key is never stored in the repository: if it is not provided, a random one is
generated on first start and kept in the data directory with restrictive permissions.
"""

from __future__ import annotations

import os
import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal

from pydantic import Field, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

REPO_ROOT = Path(__file__).resolve().parents[3]
MIN_SECRET_LENGTH = 32


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_prefix="VIGIL_",
        env_file=REPO_ROOT / ".env",  # fixed path: independent of the working directory
        env_file_encoding="utf-8",
        extra="ignore",
    )

    environment: Literal["development", "production", "test"] = "development"
    data_dir: Path = Field(default=REPO_ROOT / "data")
    database_url: str | None = None
    secret_key: SecretStr | None = None

    @field_validator("secret_key", mode="before")
    @classmethod
    def _validate_secret_key(cls, value: object) -> object:
        if value is None or (isinstance(value, str) and not value.strip()):
            return None  # "VIGIL_SECRET_KEY=" means "generate one"
        raw = value.get_secret_value() if isinstance(value, SecretStr) else str(value)
        if len(raw) < MIN_SECRET_LENGTH:
            raise ValueError(f"secret_key must be at least {MIN_SECRET_LENGTH} characters")
        return value

    # Host header allow-list: blocks DNS-rebinding attacks against the local API.
    allowed_hosts: list[str] = ["127.0.0.1", "localhost", "[::1]"]

    # Personal mode (default): no accounts, sign-in or sessions; the app runs as one local user.
    # Set VIGIL_AUTH_ENABLED=true to require accounts and sessions again.
    auth_enabled: bool = False

    session_idle_minutes: int = 60
    session_absolute_hours: int = 12
    cookie_name: str = "vigil_session"
    csrf_cookie_name: str = "vigil_csrf"
    login_max_attempts: int = 5
    login_lockout_minutes: int = 15
    login_rate_limit_per_minute: int = 20
    max_upload_mb: int = 25
    frontend_dist: Path = REPO_ROOT / "frontend" / "dist"

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def resolved_database_url(self) -> str:
        if self.database_url:
            return self.database_url
        return f"sqlite:///{(self.data_dir / 'vigil.db').as_posix()}"

    @property
    def attachments_dir(self) -> Path:
        return self.data_dir / "attachments"

    def ensure_data_dirs(self) -> None:
        self.data_dir.mkdir(parents=True, exist_ok=True)
        self.attachments_dir.mkdir(parents=True, exist_ok=True)

    def get_secret_key(self) -> str:
        """Return the configured secret key or a persisted, auto-generated one.

        The generated key is created atomically (``O_EXCL``) with mode 0600 from the start,
        so two processes starting together end up sharing one key and the file is never
        briefly world-readable.
        """
        if self.secret_key is not None:
            return self.secret_key.get_secret_value()
        key_file = self.data_dir / "secret.key"
        self.ensure_data_dirs()
        try:
            fd = os.open(key_file, os.O_CREAT | os.O_EXCL | os.O_WRONLY, 0o600)
        except FileExistsError:
            return self._read_key_file(key_file)
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(secrets.token_urlsafe(64))
        return self._read_key_file(key_file)

    @staticmethod
    def _read_key_file(key_file: Path) -> str:
        key = key_file.read_text(encoding="utf-8").strip()
        if len(key) < MIN_SECRET_LENGTH:
            raise RuntimeError(
                f"{key_file} is empty or too short; delete it to generate a new key "
                "(this invalidates existing sessions)."
            )
        return key


@lru_cache
def get_settings() -> Settings:
    return Settings()
