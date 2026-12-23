"""Request body size limit for file uploads, enforced while the body is being received.

FastAPI parses a multipart body into a temporary file *before* the endpoint runs, so a check
inside the endpoint comes too late: a body with a false or missing ``Content-Length`` would be
spooled to disk in full. This pure-ASGI middleware refuses a declared oversize at once and counts
the bytes of the stream otherwise, aborting with 413 as soon as the limit is passed.
"""

from __future__ import annotations

import json
import logging
import re
from collections.abc import Callable

from starlette.types import ASGIApp, Message, Receive, Scope, Send

from app.core.errors import error_body

logger = logging.getLogger(__name__)

UPLOAD_PATH = re.compile(
    r"^/api/projects/[^/]+/("
    r"(findings|vulnerabilities)/[^/]+/evidence/file"
    r"|journal/[^/]+/attachments"
    r"|imports/nmap/(preview|apply)"
    r")$"
)
MULTIPART_OVERHEAD = 64 * 1024  # framing and the title field


class UploadSizeLimitMiddleware:
    def __init__(self, app: ASGIApp, max_upload_mb: Callable[[], int]) -> None:
        self.app = app
        self._max_mb = max_upload_mb  # a callable: the setting is read per request

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        if (
            scope["type"] != "http"
            or scope["method"] != "POST"
            or not UPLOAD_PATH.match(scope["path"])
        ):
            await self.app(scope, receive, send)
            return

        max_mb = self._max_mb()
        limit = max_mb * 1024 * 1024 + MULTIPART_OVERHEAD
        declared = dict(scope["headers"]).get(b"content-length", b"")
        if declared.isdigit() and int(declared) > limit:
            await self._reject(send, max_mb)
            return

        received = 0
        started = False  # the application has begun its own response
        rejected = False  # we answered 413; whatever the application says now is dropped

        async def counting_receive() -> Message:
            nonlocal received, rejected
            if rejected:
                return {"type": "http.disconnect"}
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit and not started:
                    # Answer here: FastAPI would turn an exception raised while parsing the
                    # body into a generic 400. The application then sees a closed connection.
                    rejected = True
                    await self._reject(send, max_mb)
                    return {"type": "http.disconnect"}
            return message

        async def tracking_send(message: Message) -> None:
            nonlocal started
            if rejected:
                return
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, counting_receive, tracking_send)
        except Exception as exc:
            # After our 413 the application only sees a dropped connection; that is expected.
            if not rejected:
                raise
            logger.debug("upload rejected as too large; application stopped with %r", exc)

    async def _reject(self, send: Send, max_mb: int) -> None:
        body = json.dumps(error_body("attachment.too_large", {"max_mb": max_mb})).encode()
        await send(
            {
                "type": "http.response.start",
                "status": 413,
                "headers": [
                    (b"content-type", b"application/json"),
                    (b"content-length", str(len(body)).encode()),
                    (b"connection", b"close"),
                ],
            }
        )
        await send({"type": "http.response.body", "body": body})
