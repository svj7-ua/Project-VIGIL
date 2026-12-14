"""Security primitives: password hashing and opaque token handling.

Authentication flows (login, sessions, CSRF) are built on top of these in Phase 2.
"""

from __future__ import annotations

import hashlib
import hmac
import secrets

from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError

# Argon2id with the library's RFC 9106 "low memory" defaults (64 MiB, t=3, p=4).
_hasher = PasswordHasher()

MIN_PASSWORD_LENGTH = 12
MAX_PASSWORD_LENGTH = 256  # bound hashing cost / avoid DoS with huge inputs


class PasswordPolicyError(ValueError):
    """Raised with a stable code (``password.too_short`` / ``password.too_long``)."""

    def __init__(self, code: str) -> None:
        self.code = code
        super().__init__(code)


def hash_password(password: str) -> str:
    if len(password) < MIN_PASSWORD_LENGTH:
        raise PasswordPolicyError("password.too_short")
    if len(password) > MAX_PASSWORD_LENGTH:
        raise PasswordPolicyError("password.too_long")
    return _hasher.hash(password)


def verify_password(password_hash: str, password: str) -> bool:
    if len(password) > MAX_PASSWORD_LENGTH:  # never spend hashing time on huge inputs
        return False
    try:
        return _hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def password_needs_rehash(password_hash: str) -> bool:
    return _hasher.check_needs_rehash(password_hash)


def generate_token(nbytes: int = 32) -> str:
    """Random URL-safe token (256 bits by default) for sessions and CSRF."""
    return secrets.token_urlsafe(nbytes)


def hash_token(token: str) -> str:
    """Tokens are stored hashed so a database leak does not expose live sessions."""
    return hashlib.sha256(token.encode("utf-8")).hexdigest()


def tokens_match(a: str, b: str) -> bool:
    return hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))
