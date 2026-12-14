"""Phase 5 hardening: body size limit, whole-file text validation, traces, audit, export names."""

from __future__ import annotations

import io
from collections.abc import Iterator
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.core.limits import UploadSizeLimitMiddleware
from app.core.uploads import CHUNK, TextChecker, store_upload
from app.modules.audit import service as audit
from app.modules.audit.models import AuditLogEntry
from app.modules.auth.models import User
from tests.conftest import Api, make_user
from tests.helpers import setup_project
from tests.test_vulnerabilities import vuln

PATH = "/api/projects/p1/findings/f1/evidence/file"


def limited_app(calls: list[int]) -> TestClient:
    async def inner(scope, receive, send):
        body = await Request(scope, receive).body()
        calls.append(len(body))
        await JSONResponse({"ok": True})(scope, receive, send)

    return TestClient(UploadSizeLimitMiddleware(inner, max_upload_mb=lambda: 1))


def test_limit_refuses_a_declared_oversize_without_reading_it() -> None:
    calls: list[int] = []
    client = limited_app(calls)
    r = client.post(PATH, content=b"x" * (2 * 1024 * 1024))
    assert r.status_code == 413
    assert r.json() == {"error": {"code": "attachment.too_large", "params": {"max_mb": 1}}}
    assert calls == []


def test_limit_counts_a_chunked_body_with_no_content_length() -> None:
    calls: list[int] = []
    client = limited_app(calls)

    def chunks() -> Iterator[bytes]:
        for _ in range(40):  # 40 x 64 KiB = 2.5 MiB, never announced
            yield b"y" * CHUNK

    r = client.post(PATH, content=chunks())
    assert r.status_code == 413 and r.json()["error"]["code"] == "attachment.too_large"
    assert calls == []  # the endpoint never got the whole body


def test_limit_lets_small_uploads_and_other_paths_through() -> None:
    calls: list[int] = []
    client = limited_app(calls)
    assert client.post(PATH, content=b"z" * 1000).status_code == 200
    # Other routes are not touched, whatever their size (they have their own limits).
    assert client.post("/api/projects", content=b"z" * (2 * 1024 * 1024)).status_code == 200
    assert calls == [1000, 2 * 1024 * 1024]


def test_text_checker_validates_the_whole_stream(tmp_path: Path) -> None:
    ok = TextChecker()
    # A multibyte character split across two chunks is fine...
    euro = "€".encode()
    assert ok.feed(b"a" + euro[:2]) and ok.feed(euro[2:] + b"b") and ok.finish()
    # ...but a stream that ends in the middle of one is not.
    cut = TextChecker()
    assert cut.feed(b"a" + euro[:2]) and not cut.finish()

    # Text for 5 KiB (past the first 4 KiB that used to be the only thing inspected), then binary.
    payload = b"hello world\n" * 500 + b"\x00\x01\x02binary"
    from app.core.errors import ValidationFailedError

    try:
        store_upload(io.BytesIO(payload), "notes.txt", tmp_path, max_bytes=1 << 20)
    except ValidationFailedError as exc:
        assert exc.code == "attachment.content_mismatch"
    else:
        raise AssertionError("binary tail accepted as text")
    assert list(tmp_path.iterdir()) == []  # nothing left behind


def test_text_with_valid_multibyte_across_the_chunk_boundary_is_accepted(tmp_path: Path) -> None:
    data = b"a" * (CHUNK - 1) + "€".encode() + b"tail"
    stored = store_upload(io.BytesIO(data), "x.txt", tmp_path, max_bytes=1 << 20)
    assert stored.size_bytes == len(data) and stored.mime_type.startswith("text/")


def test_deleting_a_port_leaves_a_trace_on_its_vulnerabilities(authed: Api) -> None:
    pid, hid, port = setup_project(authed)
    v = vuln(authed, pid, hid, port_id=port, title="TLS weak")
    assert authed.delete(f"/api/projects/{pid}/ports/{port}").status_code == 204
    events = authed.get(
        f"/api/projects/{pid}/activity", params={"entity_type": "vulnerability"}
    ).json()["items"]
    trace = [e for e in events if e["entity_id"] == v["id"] and e["action"] == "updated"]
    assert trace and trace[0]["changes"]["port"][1] is None
    assert trace[0]["changes"]["port"][0].endswith(":443/tcp")
    assert authed.get(f"/api/projects/{pid}/vulnerabilities/{v['id']}").json()["port_id"] is None


def test_audit_keeps_the_username_after_the_account_is_deleted(db: Session) -> None:
    user = make_user(db, "temporary")
    audit.log(db, "demo.event", user_id=user.id)
    db.commit()
    db.delete(user)
    db.commit()
    entry = db.scalar(select(AuditLogEntry).where(AuditLogEntry.event == "demo.event"))
    assert entry.user_id is None and entry.username == "temporary"


def test_export_replaces_user_ids_with_names(authed: Api, second_client: Api, db: Session) -> None:
    pid, hid, _ = setup_project(authed)
    authed.post(f"/api/projects/{pid}/notes", json={"body": "hello", "host_id": hid})
    data = authed.get(f"/api/projects/{pid}/export.json").json()
    note = data["notes"][0]
    assert "author_id" not in note and note["author_name"]
    assert "created_by" not in data["project"] and data["project"]["created_by_name"]
    assert all("user_id" not in e and e["user_name"] for e in data["activity"])
    # No UUID of a user survives anywhere in the document.
    user_ids = {str(u.id) for u in db.scalars(select(User))}
    text = authed.get(f"/api/projects/{pid}/export.json").text
    assert not any(uid in text for uid in user_ids)


def test_the_real_app_refuses_oversized_uploads_early_and_with_security_headers(
    authed: Api, settings
) -> None:
    from tests.test_evidence import files_on_disk
    from tests.test_findings import finding

    settings.max_upload_mb = 1
    pid, _hid, _ = setup_project(authed)
    f = finding(authed, pid)
    url = f"/api/projects/{pid}/findings/{f['id']}/evidence/file"

    def body() -> Iterator[bytes]:  # chunked: no Content-Length is ever sent
        yield (
            b'--B\r\nContent-Disposition: form-data; name="title"\r\n\r\nbig\r\n'
            b'--B\r\nContent-Disposition: form-data; name="file"; filename="a.txt"\r\n'
            b"Content-Type: text/plain\r\n\r\n"
        )
        for _ in range(40):
            yield b"a" * CHUNK
        yield b"\r\n--B--\r\n"

    r = authed.client.post(
        url,
        content=body(),
        headers=authed._headers({"Content-Type": "multipart/form-data; boundary=B"}),
    )
    assert r.status_code == 413 and r.json()["error"]["code"] == "attachment.too_large"
    assert "default-src" in r.headers["content-security-policy"]  # still got the headers
    assert files_on_disk(settings) == []
