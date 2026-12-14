"""Serve the built frontend (``frontend/dist``) from FastAPI.

Going through the app means the SPA gets the same security headers (strict CSP) as the API.
In development the Vite dev server is used instead and this is simply not mounted.
"""

from __future__ import annotations

from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from starlette.staticfiles import StaticFiles

from app.core.errors import NotFoundError


def _is_safe_relative(path: str) -> bool:
    """True for a plain relative URL path: no backslash, drive/stream colon, NUL or dot segments."""
    if not path or any(ch in path for ch in ("\\", ":", "\x00")) or path.startswith("/"):
        return False
    return all(part not in ("", ".", "..") for part in path.split("/"))


def mount_frontend(app: FastAPI, dist: Path) -> bool:
    """Mount the SPA if it has been built. Returns whether it was mounted."""
    index = dist / "index.html"
    if not index.is_file():
        return False
    root = dist.resolve()

    assets = dist / "assets"
    if assets.is_dir():
        app.mount("/assets", StaticFiles(directory=assets), name="assets")

    @app.get("/{path:path}", include_in_schema=False)
    def spa(path: str) -> FileResponse:
        if path == "api" or path.startswith("api/"):
            raise NotFoundError()  # unknown API routes stay JSON 404s, never the HTML page
        # Only files inside dist/ are served directly; everything else is a client-side route
        # and gets index.html. The path is vetted *lexically* before any filesystem call:
        # on Windows `\\host\share` or `C:x` would otherwise make resolve() reach out over SMB.
        if _is_safe_relative(path):
            candidate = (root / path).resolve()
            if candidate.is_relative_to(root) and candidate.is_file():
                return FileResponse(candidate)
        return FileResponse(index, headers={"Cache-Control": "no-cache"})

    return True
