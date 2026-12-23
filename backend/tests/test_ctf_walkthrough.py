"""CTF mode: machine details, flags, walkthrough report data, commit-before-response."""

from __future__ import annotations

import typing

from app.core.deps import DbSession
from tests.conftest import Api
from tests.helpers import make_project, setup_project
from tests.test_evidence import PNG
from tests.test_journal import entry


def test_db_session_commits_before_the_response_is_sent() -> None:
    # The default ("request") scope ends the dependency *after* the response: a client that
    # refetches at once could read data that is not committed yet (the "needs a reload" bug).
    depends = typing.get_args(DbSession)[1]
    assert depends.scope == "function"


def test_project_ctf_fields_roundtrip(authed: Api) -> None:
    pid = make_project(authed, "Cap")
    r = authed.patch(
        f"/api/projects/{pid}",
        json={
            "is_ctf": True,
            "ctf_platform": "HackTheBox",
            "ctf_difficulty": "easy",
            "ctf_os": "Linux",
            "ctf_author": "someone",
            "synopsis": "Easy Linux box.",
            "skills_required": "Web enumeration",
            "skills_learned": "IDOR\nLinux capabilities",
        },
    )
    assert r.status_code == 200, r.text
    p = r.json()
    assert p["is_ctf"] is True and p["ctf_difficulty"] == "easy"
    assert p["skills_learned"] == "IDOR\nLinux capabilities"
    # Empty optional text becomes null; a bad difficulty is refused.
    assert authed.patch(f"/api/projects/{pid}", json={"ctf_os": ""}).json()["ctf_os"] is None
    assert authed.patch(f"/api/projects/{pid}", json={"ctf_difficulty": "x"}).status_code == 422
    # Null on a NOT NULL field is ignored, not a 500.
    assert authed.patch(f"/api/projects/{pid}", json={"is_ctf": None}).json()["is_ctf"] is True
    # Creating behaves the same as editing for empty optional text.
    created = authed.post(
        "/api/projects",
        json={
            "name": "Lame",
            "start_date": "2026-01-01",
            "is_ctf": True,
            "ctf_os": "",
            "ctf_author": "",
        },
    ).json()
    assert created["ctf_os"] is None and created["ctf_author"] is None


def test_flags_lifecycle(authed: Api) -> None:
    pid, hid, _ = setup_project(authed)
    e = entry(authed, pid, "Root shell", category="privilege_escalation", host_id=hid)
    r = authed.post(
        f"/api/projects/{pid}/flags",
        json={
            "kind": "root",
            "name": "root.txt",
            "value": "abc123",
            "location": "/root/root.txt",
            "method": "python3.8 cap_setuid",
            "journal_entry_id": e["id"],
        },
    )
    assert r.status_code == 201, r.text
    flag = r.json()
    assert flag["host_id"] == hid and flag["target_label"] == "10.0.0.1"  # from the entry
    assert authed.get(f"/api/projects/{pid}/flags").json()[0]["value"] == "abc123"

    upd = authed.patch(f"/api/projects/{pid}/flags/{flag['id']}", json={"value": "zzz"})
    assert upd.status_code == 200 and upd.json()["value"] == "zzz"
    assert upd.json()["journal_entry_id"] == e["id"]  # untouched

    empty = authed.post(f"/api/projects/{pid}/flags", json={"kind": "user"})
    assert empty.status_code == 422

    # Deleting the entry keeps the flag (link set to null).
    assert authed.delete(f"/api/projects/{pid}/journal/{e['id']}").status_code == 204
    assert authed.get(f"/api/projects/{pid}/flags").json()[0]["journal_entry_id"] is None

    activity = authed.get(f"/api/projects/{pid}/activity").json()
    assert "zzz" not in str(activity) and "abc123" not in str(activity)  # never logged

    assert authed.delete(f"/api/projects/{pid}/flags/{flag['id']}").status_code == 204
    assert authed.get(f"/api/projects/{pid}/flags").json() == []


def test_flag_host_follows_the_entry_only_when_not_chosen(authed: Api) -> None:
    pid, hid, _ = setup_project(authed)
    e = entry(authed, pid, "Shell", host_id=hid)
    # Explicit null means "no host", even though the entry has one.
    unlinked = authed.post(
        f"/api/projects/{pid}/flags",
        json={"value": "a", "journal_entry_id": e["id"], "host_id": None},
    ).json()
    assert unlinked["host_id"] is None
    # Not sent: taken from the entry. Then cleared on edit without coming back.
    linked = authed.post(
        f"/api/projects/{pid}/flags", json={"value": "b", "journal_entry_id": e["id"]}
    ).json()
    assert linked["host_id"] == hid
    cleared = authed.patch(f"/api/projects/{pid}/flags/{linked['id']}", json={"host_id": None})
    assert cleared.json()["host_id"] is None


def test_flags_are_in_the_json_export(authed: Api) -> None:
    import json

    pid, _, _ = setup_project(authed)
    authed.post(f"/api/projects/{pid}/flags", json={"name": "user.txt", "value": "u53r"})
    data = json.loads(authed.get(f"/api/projects/{pid}/export.json").content)
    assert [(f["name"], f["value"]) for f in data["flags"]] == [("user.txt", "u53r")]


def test_flags_are_project_scoped(authed: Api) -> None:
    pid, _, _ = setup_project(authed)
    other = make_project(authed, "Other")
    flag = authed.post(f"/api/projects/{pid}/flags", json={"value": "x"}).json()
    assert authed.patch(f"/api/projects/{other}/flags/{flag['id']}", json={}).status_code == 404
    foreign = entry(authed, other, "elsewhere")
    r = authed.post(
        f"/api/projects/{pid}/flags", json={"value": "y", "journal_entry_id": foreign["id"]}
    )
    assert r.status_code == 404


def test_walkthrough_groups_entries_by_phase(authed: Api) -> None:
    pid, hid, port = setup_project(authed)
    entry(
        authed,
        pid,
        "Nmap",
        category="scanning",
        occurred_at="2026-01-01T10:00:00Z",
        command="nmap -sC -sV 10.0.0.1",
    )
    shot = entry(authed, pid, "IDOR", category="exploitation", occurred_at="2026-01-01T11:00:00Z")
    up = authed.post(
        f"/api/projects/{pid}/journal/{shot['id']}/attachments",
        files={"file": ("shot.png", PNG, "image/png")},
    )
    assert up.status_code == 201, up.text
    entry(authed, pid, "Dead end", category="enumeration", in_report=False)
    entry(authed, pid, "Root", category="privilege_escalation", occurred_at="2026-01-01T12:00:00Z")
    entry(authed, pid, "Thoughts", category="my-own-category")
    authed.post(f"/api/projects/{pid}/flags", json={"kind": "user", "value": "u"})

    r = authed.get(f"/api/projects/{pid}/walkthrough")
    assert r.status_code == 200, r.text
    w = r.json()
    assert [s["key"] for s in w["sections"]] == [
        "enumeration",
        "foothold",
        "privilege_escalation",
        "notes",
    ]
    assert [e["title"] for e in w["sections"][0]["entries"]] == ["Nmap"]
    foothold = w["sections"][1]["entries"][0]
    assert foothold["attachments"][0]["previewable"] is True
    assert w["skipped_entries"] == 1
    assert w["hosts"][0]["id"] == hid and w["hosts"][0]["ports"][0]["number"] == 443
    assert w["flags"][0]["value"] == "u"
    assert w["project"]["is_ctf"] is False
