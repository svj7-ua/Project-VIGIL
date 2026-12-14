from __future__ import annotations

from pathlib import Path

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.shared.enums import ProjectRole
from tests.conftest import Api
from tests.helpers import login_as, make_project, setup_project
from tests.test_findings import finding
from tests.test_vulnerabilities import vuln

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 64


def upload(authed: Api, url: str, name: str, data: bytes, title: str = "Screenshot"):
    return authed.client.post(
        url,
        data={"title": title},
        files={"file": (name, data, "application/octet-stream")},
        headers=authed._headers(),
    )


def files_on_disk(settings: Settings) -> list[Path]:
    root = settings.attachments_dir
    return [p for p in root.rglob("*") if p.is_file()] if root.exists() else []


def test_text_evidence_lifecycle(authed: Api) -> None:
    pid, hid, _ = setup_project(authed)
    f = finding(authed, pid)
    url = f"/api/projects/{pid}/findings/{f['id']}/evidence"
    r = authed.post(url, json={"title": "nmap output", "content": "22/tcp open ssh"})
    assert r.status_code == 201
    ev = r.json()
    assert ev["kind"] == "text" and ev["content"] == "22/tcp open ssh" and ev["attachment"] is None
    assert authed.get(url).json()[0]["id"] == ev["id"]
    assert authed.get(f"/api/projects/{pid}/findings/{f['id']}").json()["evidence_count"] == 1

    r = authed.patch(f"/api/projects/{pid}/evidence/{ev['id']}", json={"content": "updated"})
    assert r.json()["content"] == "updated"
    assert authed.post(url, json={"title": "x", "content": ""}).status_code == 422
    assert authed.delete(f"/api/projects/{pid}/evidence/{ev['id']}").status_code == 204
    assert authed.get(url).json() == []


def test_file_evidence_upload_preview_download_and_delete(authed: Api, settings: Settings) -> None:
    pid, hid, _ = setup_project(authed)
    v = vuln(authed, pid, hid)
    url = f"/api/projects/{pid}/vulnerabilities/{v['id']}/evidence/file"
    r = upload(authed, url, "..\\..\\evil/shot.png", PNG)
    assert r.status_code == 201, r.text
    ev = r.json()
    att = ev["attachment"]
    assert ev["kind"] == "image" and att["original_filename"] == "shot.png"
    assert att["mime_type"] == "image/png" and att["previewable"] is True
    assert att["size_bytes"] == len(PNG) and len(att["sha256"]) == 64
    assert len(files_on_disk(settings)) == 1
    assert att["id"] not in files_on_disk(settings)[0].name  # random on-disk name

    base = f"/api/projects/{pid}/evidence/{ev['id']}/file"
    d = authed.get(base)
    assert d.content == PNG
    assert d.headers["content-disposition"].startswith("attachment")
    assert d.headers["x-content-type-options"] == "nosniff"
    assert "sandbox" in d.headers["content-security-policy"]
    assert authed.get(f"{base}?inline=true").headers["content-disposition"].startswith("inline")

    assert authed.delete(f"/api/projects/{pid}/evidence/{ev['id']}").status_code == 204
    assert files_on_disk(settings) == []  # file removed after commit
    assert authed.get(base).status_code == 404


def test_non_image_files_never_inline(authed: Api) -> None:
    pid, hid, _ = setup_project(authed)
    f = finding(authed, pid)
    url = f"/api/projects/{pid}/findings/{f['id']}/evidence/file"
    ev = upload(authed, url, "scan.log", b"line one\nline two\n").json()
    assert ev["kind"] == "file" and ev["attachment"]["previewable"] is False
    d = authed.get(f"/api/projects/{pid}/evidence/{ev['id']}/file?inline=true")
    assert d.headers["content-disposition"].startswith("attachment")


def test_hostile_uploads_are_rejected_and_leave_nothing(authed: Api, settings: Settings) -> None:
    pid, hid, _ = setup_project(authed)
    f = finding(authed, pid)
    url = f"/api/projects/{pid}/findings/{f['id']}/evidence/file"
    cases = [
        ("a.svg", b"<svg onload=alert(1)/>", "attachment.type_not_allowed"),
        ("a.html", b"<script>1</script>", "attachment.type_not_allowed"),
        ("a.exe", b"MZ\x90\x00", "attachment.type_not_allowed"),
        ("a.png", b"<html><script>alert(1)</script>", "attachment.content_mismatch"),
        ("a.log", b"\x00\x01binary", "attachment.content_mismatch"),
        ("a.png", b"", "attachment.empty"),
    ]
    for name, data, code in cases:
        r = upload(authed, url, name, data)
        assert r.status_code == 422 and r.json()["error"]["code"] == code, (name, r.text)
    assert files_on_disk(settings) == []
    assert authed.get(f"/api/projects/{pid}/findings/{f['id']}/evidence").json() == []


def test_size_limit(authed: Api, settings: Settings) -> None:
    settings.max_upload_mb = 1
    pid, hid, _ = setup_project(authed)
    f = finding(authed, pid)
    url = f"/api/projects/{pid}/findings/{f['id']}/evidence/file"
    big = b"\x89PNG\r\n\x1a\n" + b"0" * (1024 * 1024)
    r = upload(authed, url, "big.png", big)
    assert r.status_code == 413 and r.json()["error"]["code"] == "attachment.too_large"
    assert files_on_disk(settings) == []


def test_deleting_a_finding_or_vulnerability_removes_its_files(
    authed: Api, settings: Settings
) -> None:
    pid, hid, _ = setup_project(authed)
    f = finding(authed, pid)
    v = vuln(authed, pid, hid)
    upload(authed, f"/api/projects/{pid}/findings/{f['id']}/evidence/file", "a.png", PNG)
    upload(authed, f"/api/projects/{pid}/vulnerabilities/{v['id']}/evidence/file", "b.png", PNG)
    assert len(files_on_disk(settings)) == 2
    assert authed.delete(f"/api/projects/{pid}/findings/{f['id']}").status_code == 204
    assert len(files_on_disk(settings)) == 1
    assert authed.delete(f"/api/projects/{pid}/vulnerabilities/{v['id']}").status_code == 204
    assert files_on_disk(settings) == []


def test_deleting_the_project_removes_the_whole_folder(authed: Api, settings: Settings) -> None:
    pid, hid, _ = setup_project(authed)
    f = finding(authed, pid)
    upload(authed, f"/api/projects/{pid}/findings/{f['id']}/evidence/file", "a.png", PNG)
    other = make_project(authed, "Other")
    g = finding(authed, other)
    upload(authed, f"/api/projects/{other}/findings/{g['id']}/evidence/file", "c.png", PNG)
    assert len(files_on_disk(settings)) == 2
    assert authed.delete(f"/api/projects/{pid}").status_code == 204
    left = files_on_disk(settings)
    assert len(left) == 1 and left[0].parent.name == other  # only the other project's file


def test_evidence_is_isolated_between_projects_and_roles(
    authed: Api, second_client: Api, db: Session
) -> None:
    pid, hid, _ = setup_project(authed)
    f = finding(authed, pid)
    ev = upload(
        authed, f"/api/projects/{pid}/findings/{f['id']}/evidence/file", "a.png", PNG
    ).json()
    file_url = f"/api/projects/{pid}/evidence/{ev['id']}/file"

    login_as(second_client, db, None, "mallory", ProjectRole.VIEWER)
    assert second_client.get(file_url).status_code == 404
    mine = make_project(second_client, "Mine")
    # Evidence id of another project, requested under my own project: not found.
    assert second_client.get(f"/api/projects/{mine}/evidence/{ev['id']}/file").status_code == 404
    assert second_client.delete(f"/api/projects/{mine}/evidence/{ev['id']}").status_code == 404
    assert (
        second_client.post(
            f"/api/projects/{mine}/findings/{f['id']}/evidence", json={"title": "x", "content": "y"}
        ).status_code
        == 404
    )

    login_as(second_client, db, pid, "bob", ProjectRole.VIEWER)
    assert second_client.get(file_url).content == PNG
    r = second_client.delete(f"/api/projects/{pid}/evidence/{ev['id']}")
    assert r.status_code == 403
    r = upload(second_client, f"/api/projects/{pid}/findings/{f['id']}/evidence/file", "a.png", PNG)
    assert r.status_code == 403


def test_deleting_a_host_removes_the_files_of_its_vulnerabilities(
    authed: Api, settings: Settings
) -> None:
    pid, hid, _ = setup_project(authed)
    v = vuln(authed, pid, hid)
    r = upload(
        authed, f"/api/projects/{pid}/vulnerabilities/{v['id']}/evidence/file", "a.txt", b"hello"
    )
    assert r.status_code == 201, r.text
    assert len(files_on_disk(settings)) == 1
    assert authed.delete(f"/api/projects/{pid}/hosts/{hid}").status_code == 204
    assert files_on_disk(settings) == []


def test_references_reject_executable_schemes(authed: Api) -> None:
    pid, hid, _ = setup_project(authed)
    base = {"host_id": hid, "title": "x", "severity": "low"}
    for bad in ("javascript:alert(1)", "  JaVa\tScript:alert(1)", "data:text/html,x"):
        r = authed.post(f"/api/projects/{pid}/vulnerabilities", json={**base, "references": [bad]})
        assert r.status_code == 422, bad
    ok = authed.post(
        f"/api/projects/{pid}/vulnerabilities",
        json={**base, "references": ["https://nvd.nist.gov", "CVE: see vendor"]},
    )
    assert ok.status_code == 201
