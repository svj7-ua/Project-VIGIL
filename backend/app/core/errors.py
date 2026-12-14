"""Centralised error handling.

The API never returns human-readable messages. Every error is a stable ``code``
(e.g. ``port.duplicate``) plus optional ``params``; the frontend translates the code
into the user's language. Internal details are logged, never sent to the client.
"""

from __future__ import annotations

import logging
from typing import Any

from fastapi import FastAPI, Request, status
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException as StarletteHTTPException

logger = logging.getLogger("vigil.errors")


class DomainError(Exception):
    """Base class for expected, user-facing errors raised by the service layer."""

    status_code: int = status.HTTP_400_BAD_REQUEST
    code: str = "error.bad_request"

    def __init__(self, code: str | None = None, **params: Any) -> None:
        self.code = code or self.code
        self.params = params
        super().__init__(self.code)


class NotFoundError(DomainError):
    status_code = status.HTTP_404_NOT_FOUND
    code = "error.not_found"


class ValidationFailedError(DomainError):
    status_code = 422
    code = "error.validation"


class ConflictError(DomainError):
    status_code = status.HTTP_409_CONFLICT
    code = "error.conflict"


class UnauthorizedError(DomainError):
    status_code = status.HTTP_401_UNAUTHORIZED
    code = "error.unauthorized"


class ForbiddenError(DomainError):
    status_code = status.HTTP_403_FORBIDDEN
    code = "error.forbidden"


class RateLimitedError(DomainError):
    status_code = 429
    code = "error.rate_limited"


def error_body(code: str, params: dict[str, Any] | None = None) -> dict[str, Any]:
    return {"error": {"code": code, "params": params or {}}}


_HTTP_CODES = {
    400: "error.bad_request",
    401: "error.unauthorized",
    403: "error.forbidden",
    404: "error.not_found",
    405: "error.method_not_allowed",
    409: "error.conflict",
    413: "error.payload_too_large",
    429: "error.rate_limited",
}


def register_error_handlers(app: FastAPI) -> None:
    @app.exception_handler(DomainError)
    async def _domain(_: Request, exc: DomainError) -> JSONResponse:
        return JSONResponse(error_body(exc.code, exc.params), status_code=exc.status_code)

    @app.exception_handler(RequestValidationError)
    async def _validation(_: Request, exc: RequestValidationError) -> JSONResponse:
        fields = [
            {
                "loc": [str(p) for p in err.get("loc", ())],
                "type": err.get("type", "value_error"),
            }
            for err in exc.errors()
        ]
        return JSONResponse(
            error_body("error.validation", {"fields": fields}),
            status_code=422,
        )

    @app.exception_handler(StarletteHTTPException)
    async def _http(_: Request, exc: StarletteHTTPException) -> JSONResponse:
        code = _HTTP_CODES.get(exc.status_code, "error.http")
        return JSONResponse(
            error_body(code),
            status_code=exc.status_code,
            headers=getattr(exc, "headers", None),
        )

    @app.exception_handler(Exception)
    async def _unhandled(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("Unhandled error on %s %s", request.method, request.url.path)
        return JSONResponse(
            error_body("error.internal"),
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
        )
