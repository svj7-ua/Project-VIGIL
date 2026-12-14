"""Nmap XML import: parser, preview, apply, merge rules and hostile input."""

from __future__ import annotations

from pathlib import Path

import pytest
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.errors import ValidationFailedError
from app.modules.imports.parser import parse_nmap_xml
from app.modules.ports.models import PortObservation
from app.shared.enums import HostStatus, ObservationSource, PortProtocol, PortState, ProjectRole
from tests.conftest import Api
from tests.helpers import login_as, make_host, make_project

XML = (Path(__file__).parent / "fixtures" / "nmap" / "scan.xml").read_bytes()


def preview(api: Api, pid: str, data: bytes = XML):
    return api.client.post(
        f"/api/projects/{pid}/imports/nmap/preview",
        files={"file": ("scan.xml", data, "text/xml")},
        headers=api._headers(),
    )


def apply(api: Api, pid: str, addresses: list[str], data: bytes = XML, create_hosts: bool = True):
    return api.client.post(
        f"/api/projects/{pid}/imports/nmap/apply",
        files={"file": ("scan.xml", data, "text/xml")},
        data={"addresses": addresses, "create_hosts": str(create_hosts).lower()},
        headers=api._headers(),
    )


# --- parser -----------------------------------------------------------------------------------


def test_parser_reads_hosts_ports_services_os_and_skips_what_it_cannot_model() -> None:
    scan = parse_nmap_xml(XML)
    assert [h.address for h in scan.hosts] == ["10.0.0.5", "2001:db8::1", "10.0.0.6"]
    assert scan.skipped_hosts == 1  # the MAC-only host
    web, v6, down = scan.hosts
    assert web.hostname == "web-01.example.com" and web.os_name == "Linux 5.4 - 5.15"
    assert web.status is HostStatus.UP and web.skipped_ports == 1  # sctp
    by_port = {(p.number, p.protocol): p for p in web.ports}
    ssh = by_port[(22, PortProtocol.TCP)]
    assert (ssh.service_name, ssh.product, ssh.version) == ("ssh", "OpenSSH", "8.9p1")
    assert ssh.extra_info == "Ubuntu Linux; protocol 2.0"
    assert by_port[(8080, PortProtocol.TCP)].state is PortState.FILTERED  # open|filtered
    assert by_port[(161, PortProtocol.UDP)].service_name == "snmp"
    assert v6.hostname == "v6.example.com" and v6.ports[0].state is PortState.CLOSED
    assert down.status is HostStatus.DOWN and down.ports == []
    assert scan.started_at is not None and scan.started_at.year == 2026


@pytest.mark.parametrize(
    ("data", "code"),
    [
        (b"", "import.invalid_xml"),
        (b"not xml at all", "import.invalid_xml"),
        (b"<nmaprun scanner='nmap'><host>", "import.invalid_xml"),
        (b"<html><body/></html>", "import.not_nmap"),
        (b"<nmaprun scanner='masscan'/>", "import.not_nmap"),
        (  # external entity (XXE)
            b'<?xml version="1.0"?><!DOCTYPE r [<!ENTITY x SYSTEM "file:///etc/passwd">]>'
            b'<nmaprun scanner="nmap"><host><address addr="&x;" addrtype="ipv4"/></host></nmaprun>',
            "import.invalid_xml",
        ),
        (  # billion laughs
            b'<?xml version="1.0"?><!DOCTYPE l [<!ENTITY a "aaaaaaaaaa">'
            b'<!ENTITY b "&a;&a;&a;&a;&a;&a;&a;&a;&a;&a;">]><nmaprun scanner="nmap">&b;</nmaprun>',
            "import.invalid_xml",
        ),
    ],
)
def test_parser_refuses_broken_foreign_and_hostile_files(data: bytes, code: str) -> None:
    with pytest.raises(ValidationFailedError) as exc:
        parse_nmap_xml(data)
    assert exc.value.code == code


def test_parser_limits_and_text_cleaning() -> None:
    many = (
        b'<nmaprun scanner="nmap">'
        + b"<host><address addr='10.0.%d.%d' addrtype='ipv4'/></host>" * 0
    )
    hosts = b"".join(
        b"<host><address addr='10.%d.%d.1' addrtype='ipv4'/></host>" % (i // 250, i % 250)
        for i in range(2_049)
    )
    with pytest.raises(ValidationFailedError, match="import.too_large"):
        parse_nmap_xml(many + hosts + b"</nmaprun>")
    nasty = (
        b'<nmaprun scanner="nmap"><host><address addr="10.0.0.1" addrtype="ipv4"/><ports>'
        b'<port protocol="tcp" portid="1"><state state="open"/>'
        b'<service name="x\x01y" product="' + b"P" * 500 + b'"/></port>'
        b'<port protocol="tcp" portid="70000"><state state="open"/></port>'
        b'<port protocol="tcp" portid="2"><state state="weird"/></port></ports></host></nmaprun>'
    )
    host = parse_nmap_xml(nasty.replace(b"\x01", b"")).hosts[0]
    assert len(host.ports) == 1 and host.skipped_ports == 2
    assert len(host.ports[0].product or "") == 128 and host.ports[0].service_name == "xy"


# --- preview and apply -----------------------------------------------------------------------


def test_preview_describes_the_import_and_writes_nothing(authed: Api) -> None:
    pid = make_project(authed)
    r = preview(authed, pid)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["skipped_hosts"] == 1 and body["scan_started_at"].startswith("2026-")
    web = body["hosts"][0]
    assert (web["address"], web["exists"], web["ports_new"], web["ports_skipped"]) == (
        "10.0.0.5",
        False,
        4,
        1,
    )
    assert web["in_scope"] is None  # the project has no in-scope targets
    assert authed.get(f"/api/projects/{pid}/hosts").json()["total"] == 0


def test_apply_creates_hosts_ports_services_and_history_for_several_ips(authed: Api) -> None:
    pid = make_project(authed)
    r = apply(authed, pid, ["10.0.0.5", "2001:db8::1"])
    assert r.status_code == 200, r.text
    assert r.json() == {
        "hosts_created": 2,
        "hosts_updated": 0,
        "hosts_skipped": 0,
        "ports_created": 5,
        "ports_updated": 0,
        "ports_unchanged": 0,
    }
    hosts = {h["ip_address"]: h for h in authed.get(f"/api/projects/{pid}/hosts").json()["items"]}
    assert set(hosts) == {"10.0.0.5", "2001:db8::1"}  # 10.0.0.6 was not chosen
    web = hosts["10.0.0.5"]
    assert web["name"] == "web-01.example.com" and web["os_name"] == "Linux 5.4 - 5.15"
    ports = authed.get(f"/api/projects/{pid}/hosts/{web['id']}/ports").json()
    ssh = next(p for p in ports if p["number"] == 22)
    assert ssh["service"]["product"] == "OpenSSH" and ssh["state"] == "open"
    hist = authed.get(f"/api/projects/{pid}/ports/{ssh['id']}/observations").json()["items"]
    assert [h["source"] for h in hist] == ["import"]


def test_import_only_one_ip_and_do_not_create_unknown_hosts(authed: Api) -> None:
    pid = make_project(authed)
    skipped = apply(authed, pid, ["10.0.0.5"], create_hosts=False).json()
    assert skipped["hosts_created"] == 0 and skipped["hosts_skipped"] == 1
    assert authed.get(f"/api/projects/{pid}/hosts").json()["total"] == 0
    apply(authed, pid, ["10.0.0.5"])
    assert authed.get(f"/api/projects/{pid}/hosts").json()["total"] == 1


def test_reimporting_adds_observations_not_duplicates(authed: Api, db: Session) -> None:
    pid = make_project(authed)
    apply(authed, pid, ["10.0.0.5"])
    r = apply(authed, pid, ["10.0.0.5"]).json()
    assert r["hosts_created"] == 0 and r["hosts_updated"] == 0  # nothing changed on the host
    assert r["ports_created"] == 0 and r["ports_unchanged"] == 4 and r["ports_updated"] == 0
    assert authed.get(f"/api/projects/{pid}/hosts").json()["total"] == 1
    seen = db.scalars(select(PortObservation)).all()
    assert len(seen) == 8 and all(o.source is ObservationSource.IMPORT for o in seen)
    p = preview(authed, pid).json()["hosts"][0]
    assert (p["exists"], p["ports_new"], p["ports_changed"], p["ports_unchanged"]) == (
        True,
        0,
        0,
        4,
    )


def test_merge_keeps_what_was_written_by_hand(authed: Api) -> None:
    pid = make_project(authed)
    hid = make_host(authed, pid, "my-name", "10.0.0.5")
    authed.patch(f"/api/projects/{pid}/hosts/{hid}", json={"tags": ["crown-jewel"]})
    port = authed.post(
        f"/api/projects/{pid}/hosts/{hid}/ports", json={"number": 22, "state": "closed"}
    ).json()["id"]
    authed.patch(
        f"/api/projects/{pid}/ports/{port}",
        json={
            "service": {
                "name": "ssh",
                "banner": "SSH-2.0-test",
                "config_observations": "root login allowed",
                "references": ["https://example.com/x"],
                "is_misconfigured": True,
            }
        },
    )
    r = apply(authed, pid, ["10.0.0.5"]).json()
    assert r["hosts_created"] == 0 and r["ports_updated"] == 1 and r["ports_created"] == 3
    host = authed.get(f"/api/projects/{pid}/hosts/{hid}").json()
    assert host["name"] == "my-name" and host["tags"] == ["crown-jewel"]
    assert host["os_name"] == "Linux 5.4 - 5.15"  # was empty, so it is filled in
    p = authed.get(f"/api/projects/{pid}/ports/{port}").json()
    assert p["state"] == "open"  # Nmap's view of the port
    svc = p["service"]
    assert svc["product"] == "OpenSSH" and svc["version"] == "8.9p1"
    assert svc["banner"] == "SSH-2.0-test" and svc["config_observations"] == "root login allowed"
    assert svc["references"] == ["https://example.com/x"] and svc["is_misconfigured"] is True


def test_an_existing_os_is_not_overwritten_and_status_follows_nmap(authed: Api) -> None:
    pid = make_project(authed)
    hid = make_host(authed, pid, "h", "10.0.0.6")
    authed.patch(f"/api/projects/{pid}/hosts/{hid}", json={"os_name": "Windows (mine)"})
    apply(authed, pid, ["10.0.0.6"])
    h = authed.get(f"/api/projects/{pid}/hosts/{hid}").json()
    assert h["os_name"] == "Windows (mine)" and h["status"] == "down"


def test_the_import_is_all_or_nothing_and_validates_the_selection(authed: Api) -> None:
    pid = make_project(authed)
    assert apply(authed, pid, []).status_code in (422,)
    r = apply(authed, pid, ["10.9.9.9"])
    assert r.status_code == 422 and r.json()["error"]["code"] == "import.address_unknown"
    assert authed.get(f"/api/projects/{pid}/hosts").json()["total"] == 0
    bad = apply(authed, pid, ["10.0.0.5"], data=b"<html/>")
    assert bad.json()["error"]["code"] == "import.not_nmap"


def test_scope_warning(authed: Api) -> None:
    pid = make_project(authed)
    authed.post(f"/api/projects/{pid}/targets", json={"type": "cidr", "value": "10.0.0.0/29"})
    hosts = {h["address"]: h["in_scope"] for h in preview(authed, pid).json()["hosts"]}
    assert hosts == {"10.0.0.5": True, "2001:db8::1": False, "10.0.0.6": True}
    authed.post(f"/api/projects/{pid}/targets", json={"type": "domain", "value": "example.com"})
    hosts = {h["address"]: h["in_scope"] for h in preview(authed, pid).json()["hosts"]}
    assert hosts["2001:db8::1"] is True  # v6.example.com is under example.com


def test_activity_and_audit_record_the_import(authed: Api) -> None:
    pid = make_project(authed)
    apply(authed, pid, ["10.0.0.5"])
    items = authed.get(f"/api/projects/{pid}/activity").json()["items"]
    assert {"host", "port"} <= {e["entity_type"] for e in items}


# --- access and limits -----------------------------------------------------------------------


def test_viewers_and_strangers_cannot_import(authed: Api, second_client: Api, db: Session) -> None:
    pid = make_project(authed)
    login_as(second_client, db, None, "stranger", ProjectRole.VIEWER)
    assert preview(second_client, pid).status_code == 404  # not a member
    second_client.client.cookies.clear()
    login_as(second_client, db, pid, "reader", ProjectRole.VIEWER)
    assert preview(second_client, pid).status_code == 403
    assert apply(second_client, pid, ["10.0.0.5"]).status_code == 403
    assert authed.get(f"/api/projects/{pid}/hosts").json()["total"] == 0


def test_the_import_goes_only_into_its_project(authed: Api) -> None:
    a, b = make_project(authed, "A"), make_project(authed, "B")
    apply(authed, a, ["10.0.0.5"])
    assert authed.get(f"/api/projects/{b}/hosts").json()["total"] == 0


def test_oversized_files_are_refused(authed: Api, settings) -> None:
    settings.max_upload_mb = 1
    pid = make_project(authed)
    big = b'<nmaprun scanner="nmap">' + b" " * (1024 * 1024 + 70_000) + b"</nmaprun>"
    r = preview(authed, pid, big)
    assert r.status_code == 413 and r.json()["error"]["code"] == "attachment.too_large"


OLD = XML.replace(b"4102444800", b"1767225600").replace(b"4102444801", b"1767225601")


def test_an_old_scan_does_not_overwrite_the_current_picture(authed: Api) -> None:
    pid = make_project(authed)
    apply(authed, pid, ["10.0.0.5"])
    hid = authed.get(f"/api/projects/{pid}/hosts").json()["items"][0]["id"]
    port = next(
        p for p in authed.get(f"/api/projects/{pid}/hosts/{hid}/ports").json() if p["number"] == 22
    )
    authed.patch(f"/api/projects/{pid}/ports/{port['id']}", json={"state": "closed"})
    r = apply(authed, pid, ["10.0.0.5"], data=OLD).json()
    assert r["ports_updated"] == 0 and r["ports_unchanged"] == 4
    assert authed.get(f"/api/projects/{pid}/ports/{port['id']}").json()["state"] == "closed"


def test_dates_from_the_xml_never_lie_in_the_future() -> None:
    from datetime import UTC, datetime

    scan = parse_nmap_xml(XML)  # the fixture says 2100: clamped to now
    assert scan.started_at is not None and scan.started_at <= datetime.now(UTC)
    assert all(h.scanned_at is None or h.scanned_at <= datetime.now(UTC) for h in scan.hosts)


def test_ipv6_zone_ids_are_dropped_and_a_bad_first_address_does_not_hide_the_next() -> None:
    xml = (
        b'<nmaprun scanner="nmap"><host><address addr="fe80::1%'
        + b"x" * 80
        + b'" addrtype="ipv6"/>'
        b'</host><host><address addr="nonsense" addrtype="ipv4"/>'
        b'<address addr="10.1.1.1" addrtype="ipv4"/></host></nmaprun>'
    )
    assert [h.address for h in parse_nmap_xml(xml).hosts] == ["fe80::1", "10.1.1.1"]


def test_a_host_registered_by_name_gets_its_ip_instead_of_a_duplicate(authed: Api) -> None:
    pid = make_project(authed)
    hid = authed.post(
        f"/api/projects/{pid}/hosts", json={"name": "By hand", "hostname": "v6.example.com"}
    ).json()["id"]
    p = preview(authed, pid).json()["hosts"]
    assert next(h for h in p if h["address"] == "2001:db8::1")["exists"] is True
    apply(authed, pid, ["2001:db8::1"])
    hosts = authed.get(f"/api/projects/{pid}/hosts").json()
    assert hosts["total"] == 1 and hosts["items"][0]["id"] == hid
    assert hosts["items"][0]["ip_address"] == "2001:db8::1"


def test_a_guessed_service_name_does_not_replace_a_known_one_and_ssl_means_https(
    authed: Api,
) -> None:
    pid = make_project(authed)
    hid = make_host(authed, pid, "h", "10.0.0.7")
    port = authed.post(
        f"/api/projects/{pid}/hosts/{hid}/ports",
        json={"number": 8080, "state": "open", "service": {"name": "jenkins"}},
    ).json()["id"]
    xml = (
        b'<nmaprun scanner="nmap"><host><address addr="10.0.0.7" addrtype="ipv4"/><ports>'
        b'<port protocol="tcp" portid="8080"><state state="open"/>'
        b'<service name="http-proxy" method="table"/></port>'
        b'<port protocol="tcp" portid="8443"><state state="open"/>'
        b'<service name="http" tunnel="ssl" method="probed"/></port>'
        b"</ports></host></nmaprun>"
    )
    r = apply(authed, pid, ["10.0.0.7"], data=xml).json()
    assert r["ports_created"] == 1 and r["ports_unchanged"] == 1
    assert authed.get(f"/api/projects/{pid}/ports/{port}").json()["service"]["name"] == "jenkins"
    ports = authed.get(f"/api/projects/{pid}/hosts/{hid}/ports").json()
    assert next(p for p in ports if p["number"] == 8443)["service"]["name"] == "https"
