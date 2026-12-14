from __future__ import annotations

import csv
import io
import json

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.audit.models import AuditLogEntry
from app.shared.csv_safe import safe_cell
from app.shared.enums import ProjectRole
from tests.conftest import Api
from tests.helpers import login_as, make_host, make_project, setup_project
from tests.test_evidence import PNG, upload
from tests.test_findings import finding
from tests.test_vulnerabilities import vuln


def populate(authed: Api) -> dict:
    pid, hid, port = setup_project(authed)
    authed.post(f"/api/projects/{pid}/targets", json={"type": "domain", "value": "example.com"})
    authed.patch(
        f"/api/projects/{pid}/ports/{port}",
        json={"state": "open", "service": {"name": "https", "product": "nginx"}},
    )
    v = vuln(authed, pid, hid, title='=HYPERLINK("http://evil")', cve_id="CVE-2024-1234")
    f = finding(
        authed, pid, assets=[{"host_id": hid, "port_id": port}], vulnerability_ids=[v["id"]]
    )
    authed.post(
        f"/api/projects/{pid}/findings/{f['id']}/evidence", json={"title": "t", "content": "txt"}
    )
    r = upload(authed, f"/api/projects/{pid}/findings/{f['id']}/evidence/file", "shot.png", PNG)
    assert r.status_code == 201
    authed.post(f"/api/projects/{pid}/notes", json={"body": "note", "host_id": hid})
    return {"pid": pid, "hid": hid, "port": port, "v": v, "f": f}


def test_json_export_has_everything_and_no_file_bytes(authed: Api) -> None:
    d = populate(authed)
    r = authed.get(f"/api/projects/{d['pid']}/export.json")
    assert r.status_code == 200
    assert r.headers["content-disposition"].startswith('attachment; filename="vigil-p-')
    assert r.headers["content-type"].startswith("application/json")
    data = json.loads(r.content)
    assert data["vigil_export_version"] == 1 and data["project"]["id"] == d["pid"]
    for key in (
        "targets",
        "hosts",
        "ports",
        "vulnerabilities",
        "findings",
        "evidence",
        "notes",
        "activity",
    ):
        assert data[key], key
    f = data["findings"][0]
    assert f["vulnerability_ids"] == [d["v"]["id"]] and f["assets"][0]["port_id"] == d["port"]
    assert data["ports"][0]["service"]["name"] == "https"
    attachment = next(e["attachment"] for e in data["evidence"] if e["attachment"])
    assert attachment["original_filename"] == "shot.png" and len(attachment["sha256"]) == 64
    assert "storage_key" not in r.text and "content_base64" not in r.text


def test_csv_exports_are_safe_and_complete(authed: Api) -> None:
    d = populate(authed)
    for entity, header0 in (
        ("hosts", "name"),
        ("ports", "host"),
        ("vulnerabilities", "title"),
        ("findings", "title"),
    ):
        r = authed.get(f"/api/projects/{d['pid']}/export/{entity}.csv")
        assert r.status_code == 200, entity
        assert r.content.startswith(b"\xef\xbb\xbf")  # BOM for Excel
        rows = list(csv.reader(io.StringIO(r.content.decode("utf-8-sig"))))
        assert rows[0][0] == header0 and len(rows) == 2, entity
    vulns = list(
        csv.reader(
            io.StringIO(
                authed.get(f"/api/projects/{d['pid']}/export/vulnerabilities.csv").content.decode(
                    "utf-8-sig"
                )
            )
        )
    )
    assert vulns[1][0].startswith("'=")  # formula neutralised
    findings = list(
        csv.reader(
            io.StringIO(
                authed.get(f"/api/projects/{d['pid']}/export/findings.csv").content.decode(
                    "utf-8-sig"
                )
            )
        )
    )
    assert findings[1][6].endswith(":443/tcp") and "HYPERLINK" in findings[1][7]


def test_safe_cell() -> None:
    assert [safe_cell(x) for x in ("=1+1", "+1", "-1", "@SUM", "\tx", "ok", None, True)] == [
        "'=1+1", "'+1", "'-1", "'@SUM", "'\tx", "ok", "", "true",
    ]  # fmt: skip
    assert safe_cell(["a", "b"]) == "a | b"


def test_unknown_entity_and_audit_trail(authed: Api, db: Session) -> None:
    pid = make_project(authed)
    r = authed.get(f"/api/projects/{pid}/export/users.csv")
    assert r.status_code == 404 and r.json()["error"]["code"] == "export.unknown_entity"
    assert authed.get(f"/api/projects/{pid}/export.json").status_code == 200
    assert authed.get(f"/api/projects/{pid}/export/hosts.csv").status_code == 200
    events = db.scalars(
        select(AuditLogEntry).where(AuditLogEntry.event == "project.exported")
    ).all()
    assert sorted(e.details["export"] for e in events) == ["csv:hosts", "json"]


def test_other_projects_are_excluded_and_access_is_enforced(
    authed: Api, second_client: Api, db: Session
) -> None:
    d = populate(authed)
    other = make_project(authed, "Other")
    make_host(authed, other, "only-here", "10.9.9.9")
    data = authed.get(f"/api/projects/{d['pid']}/export.json").json()
    assert "only-here" not in json.dumps(data)

    login_as(second_client, db, None, "mallory", ProjectRole.VIEWER)
    for url in ("export.json", "export/hosts.csv"):
        r = second_client.get(f"/api/projects/{d['pid']}/{url}")
        assert r.status_code == 404 and r.json()["error"]["code"] == "project.not_found"
    # A viewer member may export.
    viewer = login_as(second_client, db, d["pid"], "vera", ProjectRole.VIEWER)
    assert viewer.get(f"/api/projects/{d['pid']}/export.json").status_code == 200


def test_safe_cell_covers_leading_blanks_newlines_and_fullwidth() -> None:
    for risky in (" =1+1", "\n=1+1", "＝1+1", "  @SUM(A1)"):
        assert safe_cell(risky).startswith("'"), risky
    assert safe_cell("plain = text") == "plain = text"
