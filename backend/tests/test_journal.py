"""Pentest journal, command library and credentials."""

from __future__ import annotations

from sqlalchemy.orm import Session

from app.core.config import Settings
from app.shared.enums import ProjectRole
from tests.conftest import Api
from tests.helpers import login_as, make_host, make_port, make_project, setup_project
from tests.test_evidence import PNG, files_on_disk
from tests.test_findings import finding
from tests.test_vulnerabilities import vuln


def entry(authed: Api, pid: str, title: str = "Nmap scan", **fields) -> dict:
    r = authed.post(f"/api/projects/{pid}/journal", json={"title": title, **fields})
    assert r.status_code == 201, r.text
    return r.json()


def listing(authed: Api, pid: str, query: str = "") -> dict:
    r = authed.get(f"/api/projects/{pid}/journal{query}")
    assert r.status_code == 200, r.text
    return r.json()


# --- journal -----------------------------------------------------------------------------------


def test_entry_lifecycle_and_derived_links(authed: Api) -> None:
    pid, hid, port = setup_project(authed)
    e = entry(
        authed,
        pid,
        "SMB enumeration",
        description="Listed shares",
        category="enumeration",
        tool="smbclient",
        command="smbclient -L //10.0.0.1 -N",
        output="Sharename Type",
        findings="Anonymous login allowed",
        tags=["smb", "SMB", " web "],
        port_id=port,
    )
    assert e["host_id"] == hid and e["port_id"] == port  # host derived from the port
    assert e["target_label"] == "10.0.0.1" and e["port_label"] == "443/tcp"
    assert e["tags"] == ["smb", "web"] and e["author_name"] == "admin"
    assert e["service_id"] is None and e["attachments"] == []

    upd = authed.patch(
        f"/api/projects/{pid}/journal/{e['id']}", json={"title": "SMB shares", "command": ""}
    )
    assert upd.status_code == 200 and upd.json()["title"] == "SMB shares"
    assert upd.json()["command"] is None and upd.json()["tool"] == "smbclient"  # untouched

    assert authed.get(f"/api/projects/{pid}/journal/{e['id']}").json()["id"] == e["id"]
    assert authed.delete(f"/api/projects/{pid}/journal/{e['id']}").status_code == 204
    assert listing(authed, pid)["total"] == 0
    assert authed.get(f"/api/projects/{pid}/journal/{e['id']}").status_code == 404


def test_timeline_filters_search_and_order(authed: Api) -> None:
    pid, hid, port = setup_project(authed)
    other_host = make_host(authed, pid, "db-01", "10.0.0.2")
    v = vuln(authed, pid, hid)
    f = finding(authed, pid)
    entry(authed, pid, "First", occurred_at="2026-03-01T10:00:00+00:00", category="scanning")
    entry(
        authed,
        pid,
        "Second",
        occurred_at="2026-03-02T10:00:00+00:00",
        host_id=hid,
        tool="Nmap",
        command="nmap -sV 10.0.0.1",
        tags=["recon"],
    )
    entry(
        authed,
        pid,
        "Third",
        occurred_at="2026-03-03T10:00:00+00:00",
        port_id=port,
        vulnerability_id=v["id"],
        finding_id=f["id"],
        output="100% done_ok",
        tags=["recon-web", "Émile"],
    )
    entry(authed, pid, "Fourth", occurred_at="2026-03-04T10:00:00+00:00", host_id=other_host)

    base = f"/api/projects/{pid}/journal"
    titles = lambda q: [i["title"] for i in listing(authed, pid, q)["items"]]  # noqa: E731
    assert titles("") == ["Fourth", "Third", "Second", "First"]  # newest first
    assert titles("?order=asc") == ["First", "Second", "Third", "Fourth"]
    assert titles(f"?host_id={hid}") == ["Third", "Second"]
    assert titles(f"?port_id={port}") == ["Third"]
    assert titles(f"?vulnerability_id={v['id']}") == ["Third"]
    assert titles(f"?finding_id={f['id']}") == ["Third"]
    assert titles("?category=scanning") == ["First"]
    assert titles("?tool=nmap") == ["Second"]
    assert titles("?q=NMAP") == ["Second"]
    assert titles("?q=100%25") == ["Third"]  # LIKE wildcards are matched literally
    assert titles("?q=done_ok") == ["Third"] and titles("?q=done_x") == []
    assert titles("?tag=recon") == ["Second"]  # "recon" does not match "recon-web"
    assert titles("?tag=RECON") == ["Second"]  # ASCII is case-insensitive
    assert titles("?tag=%C3%89mile") == ["Third"]  # non-ASCII letters match with their own case
    assert titles("?date_from=2026-03-02T00:00:00Z&date_to=2026-03-03T23:59:59Z") == [
        "Third",
        "Second",
    ]
    assert titles("?limit=1&offset=1") == ["Third"]
    assert listing(authed, pid, "?limit=1")["total"] == 4
    assert authed.get(base + "?order=sideways").status_code == 422


def test_naive_timestamps_are_read_as_utc(authed: Api) -> None:
    pid = make_project(authed)
    e = entry(authed, pid, occurred_at="2026-03-01T10:00:00")
    assert e["occurred_at"].startswith("2026-03-01T10:00:00")


def test_link_rules(authed: Api) -> None:
    pid, hid, port = setup_project(authed)
    other = make_project(authed, "Other")
    other_host = make_host(authed, other)
    other_port = make_port(authed, other, other_host)
    other_vuln = vuln(authed, other, other_host)
    other_finding = finding(authed, other)
    second_host = make_host(authed, pid, "db-01", "10.0.0.2")
    url = f"/api/projects/{pid}/journal"

    for fields, code in [
        ({"host_id": other_host}, "host.not_found"),
        ({"port_id": other_port}, "port.not_found"),
        ({"vulnerability_id": other_vuln["id"]}, "vulnerability.not_found"),
        ({"finding_id": other_finding["id"]}, "finding.not_found"),
        (
            {"credential_id": "00000000-0000-4000-8000-000000000000"},
            "credential.not_found",
        ),
    ]:
        r = authed.post(url, json={"title": "x", **fields})
        assert r.status_code == 404 and r.json()["error"]["code"] == code, fields
    r = authed.post(url, json={"title": "x", "host_id": second_host, "port_id": port})
    assert r.status_code == 422 and r.json()["error"]["code"] == "journal.port_host_mismatch"
    assert authed.post(url, json={"title": "  "}).status_code == 422
    assert authed.post(url, json={"title": "x", "tags": ["a" * 41]}).status_code == 422
    assert listing(authed, pid)["total"] == 0


def test_a_vulnerability_link_brings_its_host_and_port(authed: Api) -> None:
    pid, hid, port = setup_project(authed)
    v = vuln(authed, pid, hid, port_id=port)
    e = entry(authed, pid, vulnerability_id=v["id"])
    assert e["host_id"] == hid and e["port_id"] == port


def test_deleting_an_asset_keeps_the_entry_and_its_text_snapshot(authed: Api) -> None:
    pid, hid, port = setup_project(authed)
    e = entry(authed, pid, port_id=port)
    assert authed.delete(f"/api/projects/{pid}/hosts/{hid}").status_code == 204
    kept = authed.get(f"/api/projects/{pid}/journal/{e['id']}").json()
    assert kept["host_id"] is None and kept["port_id"] is None
    assert kept["target_label"] == "10.0.0.1" and kept["port_label"] == "443/tcp"


def test_changing_links_on_update(authed: Api) -> None:
    pid, hid, port = setup_project(authed)
    second = make_host(authed, pid, "db-01", "10.0.0.2")
    e = entry(authed, pid, port_id=port)
    r = authed.patch(
        f"/api/projects/{pid}/journal/{e['id']}", json={"host_id": second, "port_id": None}
    )
    assert r.status_code == 200
    assert r.json()["host_id"] == second and r.json()["port_id"] is None
    assert r.json()["target_label"] == "10.0.0.2" and r.json()["port_label"] is None


def test_categories_include_custom_ones_in_use(authed: Api) -> None:
    pid = make_project(authed)
    entry(authed, pid, category="phishing")
    entry(authed, pid, category="enumeration")
    cats = authed.get(f"/api/projects/{pid}/journal/categories").json()
    assert "enumeration" in cats["builtin"] and len(cats["builtin"]) == 12
    assert cats["custom"] == ["phishing"]


def test_entries_are_audited_without_leaking_into_other_projects(authed: Api) -> None:
    pid = make_project(authed)
    other = make_project(authed, "Other")
    entry(authed, pid, "Secret recon")
    assert listing(authed, other)["total"] == 0
    events = authed.get(f"/api/projects/{pid}/activity").json()["items"]
    assert any(e["entity_type"] == "journal" and e["action"] == "created" for e in events)


def test_attachments_upload_download_and_cleanup(authed: Api, settings: Settings) -> None:
    pid = make_project(authed)
    e = entry(authed, pid)
    base = f"/api/projects/{pid}/journal/{e['id']}/attachments"
    r = authed.client.post(
        base,
        files={"file": ("shot.png", PNG, "application/octet-stream")},
        headers=authed._headers(),
    )
    assert r.status_code == 201, r.text
    att = r.json()["attachments"][0]
    assert att["original_filename"] == "shot.png" and att["previewable"] is True
    assert len(files_on_disk(settings)) == 1

    d = authed.get(f"{base}/{att['id']}/file")
    assert d.status_code == 200 and d.content == PNG
    assert "attachment" in d.headers["content-disposition"]
    assert (
        "inline"
        in authed.get(f"{base}/{att['id']}/file?inline=true").headers["content-disposition"]
    )

    assert authed.delete(f"{base}/{att['id']}").status_code == 204
    assert files_on_disk(settings) == []

    authed.client.post(
        base, files={"file": ("b.png", PNG, "application/octet-stream")}, headers=authed._headers()
    )
    assert len(files_on_disk(settings)) == 1
    assert authed.delete(f"/api/projects/{pid}/journal/{e['id']}").status_code == 204
    assert files_on_disk(settings) == []  # deleting the entry removes its files


def test_hostile_attachment_is_rejected(authed: Api, settings: Settings) -> None:
    pid = make_project(authed)
    e = entry(authed, pid)
    r = authed.client.post(
        f"/api/projects/{pid}/journal/{e['id']}/attachments",
        files={"file": ("x.exe", b"MZ\x90\x00" + b"\x00" * 64, "application/octet-stream")},
        headers=authed._headers(),
    )
    assert r.status_code in (400, 415, 422)
    assert files_on_disk(settings) == []


def test_deleting_the_project_removes_journal_files(authed: Api, settings: Settings) -> None:
    pid = make_project(authed)
    e = entry(authed, pid)
    authed.client.post(
        f"/api/projects/{pid}/journal/{e['id']}/attachments",
        files={"file": ("a.png", PNG, "application/octet-stream")},
        headers=authed._headers(),
    )
    assert authed.delete(f"/api/projects/{pid}").status_code == 204
    assert files_on_disk(settings) == []


def test_attachment_of_another_entry_or_project_is_not_reachable(authed: Api) -> None:
    pid = make_project(authed)
    other = make_project(authed, "Other")
    mine = entry(authed, pid)
    theirs = entry(authed, other)
    r = authed.client.post(
        f"/api/projects/{pid}/journal/{mine['id']}/attachments",
        files={"file": ("a.png", PNG, "application/octet-stream")},
        headers=authed._headers(),
    )
    att = r.json()["attachments"][0]["id"]
    for url in (
        f"/api/projects/{other}/journal/{theirs['id']}/attachments/{att}/file",
        f"/api/projects/{other}/journal/{mine['id']}/attachments/{att}/file",
        f"/api/projects/{pid}/journal/{theirs['id']}/attachments/{att}/file",
    ):
        assert authed.get(url).status_code == 404, url


def test_archived_project_is_read_only_and_viewers_cannot_write(
    authed: Api, second_client: Api, db: Session
) -> None:
    pid = make_project(authed)
    e = entry(authed, pid)
    cmd = authed.post(f"/api/projects/{pid}/commands", json={"name": "c", "syntax": "ls"}).json()
    cred = authed.post(f"/api/projects/{pid}/credentials", json={"username": "u"}).json()

    login_as(second_client, db, pid, "eve", ProjectRole.VIEWER)
    for path in ("journal", "commands", "credentials"):
        assert second_client.get(f"/api/projects/{pid}/{path}").status_code == 200
    assert (
        second_client.post(f"/api/projects/{pid}/journal", json={"title": "x"}).status_code == 403
    )
    assert second_client.delete(f"/api/projects/{pid}/journal/{e['id']}").status_code == 403
    assert second_client.delete(f"/api/projects/{pid}/commands/{cmd['id']}").status_code == 403
    assert second_client.delete(f"/api/projects/{pid}/credentials/{cred['id']}").status_code == 403

    authed.patch(f"/api/projects/{pid}", json={"status": "archived"})
    for method, url, body in (
        ("post", f"/api/projects/{pid}/journal", {"title": "x"}),
        ("patch", f"/api/projects/{pid}/journal/{e['id']}", {"title": "y"}),
        ("delete", f"/api/projects/{pid}/journal/{e['id']}", None),
        ("post", f"/api/projects/{pid}/commands", {"name": "c", "syntax": "ls"}),
        ("post", f"/api/projects/{pid}/credentials", {"username": "u"}),
    ):
        r = getattr(authed, method)(url, **({"json": body} if body is not None else {}))
        assert r.status_code == 403 and r.json()["error"]["code"] == "project.archived", url
    assert listing(authed, pid)["total"] == 1


def test_other_users_cannot_see_a_project_they_do_not_belong_to(
    authed: Api, second_client: Api, db: Session
) -> None:
    pid = make_project(authed)
    entry(authed, pid)
    login_as(second_client, db, None, "mallory", ProjectRole.VIEWER)
    for path in ("journal", "commands", "credentials"):
        assert second_client.get(f"/api/projects/{pid}/{path}").status_code in (403, 404)


# --- commands ----------------------------------------------------------------------------------


def test_command_library(authed: Api) -> None:
    pid = make_project(authed)
    url = f"/api/projects/{pid}/commands"
    c = authed.post(
        url,
        json={
            "name": "Full TCP scan",
            "description": "All ports, service versions",
            "tool": "Nmap",
            "syntax": "nmap -sV -p- <TARGET>",
            "parameters": [{"name": "TARGET", "description": "IP", "default": "10.0.0.1"}],
            "expected_output": "Open ports",
            "category": "scanning",
            "tags": ["nmap", "Nmap", "tcp"],
        },
    )
    assert c.status_code == 201, c.text
    cid = c.json()["id"]
    assert c.json()["tags"] == ["nmap", "tcp"]
    assert c.json()["parameters"][0]["default"] == "10.0.0.1"
    authed.post(url, json={"name": "Gobuster dir", "tool": "gobuster", "syntax": "gobuster dir"})

    names = lambda q: [i["name"] for i in authed.get(url + q).json()["items"]]  # noqa: E731
    assert names("") == ["Full TCP scan", "Gobuster dir"]
    assert names("?q=-p-") == ["Full TCP scan"]
    assert names("?tool=GOBUSTER") == ["Gobuster dir"]
    assert names("?category=scanning") == ["Full TCP scan"]
    assert names("?tag=tcp") == ["Full TCP scan"]

    r = authed.patch(f"{url}/{cid}", json={"syntax": "nmap -sC -sV <TARGET>", "tool": ""})
    assert r.json()["syntax"].startswith("nmap -sC") and r.json()["tool"] is None
    assert authed.post(url, json={"name": "x", "syntax": "   "}).status_code == 422
    assert authed.delete(f"{url}/{cid}").status_code == 204
    assert authed.delete(f"{url}/{cid}").status_code == 404


def test_commands_are_isolated_between_projects(authed: Api) -> None:
    pid = make_project(authed)
    other = make_project(authed, "Other")
    c = authed.post(f"/api/projects/{pid}/commands", json={"name": "c", "syntax": "ls"}).json()
    assert authed.get(f"/api/projects/{other}/commands").json()["total"] == 0
    assert (
        authed.patch(f"/api/projects/{other}/commands/{c['id']}", json={"name": "z"}).status_code
        == 404
    )
    assert authed.delete(f"/api/projects/{other}/commands/{c['id']}").status_code == 404


# --- credentials -------------------------------------------------------------------------------


def test_credentials_lifecycle_links_and_activity_never_contains_the_secret(authed: Api) -> None:
    pid, hid, port = setup_project(authed)
    url = f"/api/projects/{pid}/credentials"
    c = authed.post(
        url,
        json={
            "username": "admin",
            "secret": "Sup3r-Secret!",
            "kind": "password",
            "source": "Found in /var/www/config.php",
            "port_id": port,
        },
    )
    assert c.status_code == 201, c.text
    body = c.json()
    assert body["host_id"] == hid and body["target_label"] == "10.0.0.1"
    assert body["secret"] == "Sup3r-Secret!" and body["validated"] is False

    authed.post(
        url, json={"username": "bob", "kind": "hash", "hash_type": "NTLM", "secret": "aad3"}
    )
    assert authed.get(f"{url}?host_id={hid}").json()["total"] == 1
    assert authed.get(f"{url}?kind=hash").json()["total"] == 1
    assert authed.get(f"{url}?q=config.php").json()["total"] == 1
    assert authed.get(f"{url}?q=Sup3r").json()["total"] == 0  # secrets are not searchable

    r = authed.patch(f"{url}/{body['id']}", json={"validated": True, "port_id": None})
    assert r.json()["validated"] is True and r.json()["port_id"] is None
    assert r.json()["host_id"] == hid

    j = entry(authed, pid, credential_id=body["id"])
    assert listing(authed, pid, f"?credential_id={body['id']}")["items"][0]["id"] == j["id"]

    events = authed.get(f"/api/projects/{pid}/activity").json()["items"]
    assert not any("Sup3r" in str(e) or "aad3" in str(e) for e in events)

    assert authed.delete(f"{url}/{body['id']}").status_code == 204
    assert authed.get(f"/api/projects/{pid}/journal/{j['id']}").json()["credential_id"] is None


def test_credential_validation(authed: Api) -> None:
    pid, hid, _ = setup_project(authed)
    other = make_project(authed, "Other")
    other_host = make_host(authed, other)
    url = f"/api/projects/{pid}/credentials"
    assert authed.post(url, json={}).status_code == 422  # needs a user name or a secret
    assert authed.post(url, json={"username": "x", "kind": "magic"}).status_code == 422
    r = authed.post(url, json={"username": "x", "host_id": other_host})
    assert r.status_code == 404 and r.json()["error"]["code"] == "host.not_found"
    c = authed.post(url, json={"username": "x"}).json()
    r = authed.patch(f"{url}/{c['id']}", json={"username": "", "secret": ""})
    assert r.status_code == 422


def test_a_vulnerability_cannot_be_combined_with_another_host(authed: Api) -> None:
    pid, hid, port = setup_project(authed)
    other = make_host(authed, pid, "db-01", "10.0.0.2")
    v = vuln(authed, pid, hid, port_id=port)
    r = authed.post(
        f"/api/projects/{pid}/journal",
        json={"title": "x", "vulnerability_id": v["id"], "host_id": other},
    )
    assert r.status_code == 422 and r.json()["error"]["code"] == "journal.vuln_host_mismatch"

    # switching an entry to another vulnerability brings that vulnerability's own host
    e = entry(authed, pid, host_id=other)
    r = authed.patch(f"/api/projects/{pid}/journal/{e['id']}", json={"vulnerability_id": v["id"]})
    assert r.status_code == 200, r.text
    assert r.json()["host_id"] == hid and r.json()["port_id"] == port


def test_moving_a_credential_to_another_host_drops_its_old_port(authed: Api) -> None:
    pid, hid, port = setup_project(authed)
    other = make_host(authed, pid, "db-01", "10.0.0.2")
    url = f"/api/projects/{pid}/credentials"
    c = authed.post(url, json={"username": "a", "secret": "b", "port_id": port}).json()
    r = authed.patch(f"{url}/{c['id']}", json={"host_id": other})
    assert r.status_code == 200, r.text
    assert r.json()["host_id"] == other and r.json()["port_id"] is None


def test_export_and_report_include_journal_and_commands_but_never_credentials(
    authed: Api,
) -> None:
    import json

    from tests.test_report_pdf import pdf_text

    pid, hid, port = setup_project(authed)
    e = entry(authed, pid, "SMB sweep", port_id=port, tool="smbclient", command="smbclient -L x")
    authed.post(
        f"/api/projects/{pid}/journal/{e['id']}/attachments",
        files={"file": ("shot.png", PNG, "image/png")},
    )
    authed.post(
        f"/api/projects/{pid}/commands", json={"name": "Shares", "syntax": "smbclient -L <T>"}
    )
    authed.post(
        f"/api/projects/{pid}/credentials", json={"username": "admin", "secret": "Sup3r-Secret!"}
    )

    out = authed.get(f"/api/projects/{pid}/export.json")
    data = json.loads(out.content)
    assert [j["title"] for j in data["journal"]] == ["SMB sweep"]
    assert data["journal"][0]["attachments"][0]["original_filename"] == "shot.png"
    assert [c["name"] for c in data["commands"]] == ["Shares"]
    assert "Sup3r-Secret!" not in out.text and "credentials" not in data
    assert "storage_key" not in out.text

    text = pdf_text(authed.get(f"/api/projects/{pid}/report.pdf?lang=en").content)
    assert "Activity journal" in text and "SMB sweep" in text and "smbclient -L x" in text
    assert "Sup3r-Secret!" not in text
