"""Nmap XML for each case of the "Enumeración de Servicios" course notes.

The fixtures mimic real Nmap output (including its ``<!DOCTYPE nmaprun>`` line) for:
a lab scan, the two-pass real-environment scan, UDP, a list of IPs (-iL) and -sn discovery.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from app.modules.imports.parser import parse_nmap_xml
from tests.conftest import Api
from tests.helpers import make_project
from tests.test_import_nmap import apply, preview

FIXTURES = Path(__file__).parent / "fixtures" / "nmap"


def xml(name: str) -> bytes:
    return (FIXTURES / name).read_bytes()


LAB = "lab_single_ip.xml"
PASS1 = "real_pass1_all_ports.xml"
PASS2 = "real_pass2_versions.xml"
UDP = "udp_top1000.xml"
LIST = "ip_list_3_hosts.xml"
SN = "network_discovery_sn.xml"
IP = "192.168.56.101"


def hosts(authed: Api, pid: str) -> list[dict]:
    return authed.get(f"/api/projects/{pid}/hosts", params={"limit": 100}).json()["items"]


def ports(authed: Api, pid: str, ip: str) -> dict[tuple[int, str], dict]:
    hid = next(h["id"] for h in hosts(authed, pid) if h["ip_address"] == ip)
    rows = authed.get(f"/api/projects/{pid}/hosts/{hid}/ports").json()
    return {(p["number"], p["protocol"]): p for p in rows}


@pytest.mark.parametrize("name", [LAB, PASS1, PASS2, UDP, LIST, SN])
def test_real_nmap_output_with_its_doctype_is_accepted(authed: Api, name: str) -> None:
    data = xml(name)
    assert b"<!DOCTYPE nmaprun>" in data  # what Nmap really writes
    scan = parse_nmap_xml(data)
    assert scan.hosts
    pid = make_project(authed)
    assert preview(authed, pid, data).status_code == 200
    r = apply(authed, pid, [h.address for h in scan.hosts], data=data)
    assert r.status_code == 200 and r.json()["hosts_created"] == len(scan.hosts)


def test_any_other_doctype_is_still_refused(authed: Api) -> None:
    bad = xml(LAB).replace(
        b"<!DOCTYPE nmaprun>", b'<!DOCTYPE nmaprun SYSTEM "http://x.test/a.dtd">'
    )
    pid = make_project(authed)
    r = preview(authed, pid, bad)
    assert r.status_code == 422 and r.json()["error"]["code"] == "import.invalid_xml"


def test_lab_scan_of_one_ip(authed: Api) -> None:
    pid = make_project(authed)
    r = apply(authed, pid, [IP], data=xml(LAB)).json()
    assert (r["hosts_created"], r["ports_created"]) == (1, 6)
    host = hosts(authed, pid)[0]
    assert host["os_name"] == "Linux 2.6.9 - 2.6.33" and host["status"] == "up"
    ftp = ports(authed, pid, IP)[(21, "tcp")]
    assert ftp["state"] == "open"
    assert (ftp["service"]["name"], ftp["service"]["product"], ftp["service"]["version"]) == (
        "ftp",
        "vsftpd",
        "2.3.4",
    )
    assert len(ports(authed, pid, IP)) == 6  # the 65 529 closed ports are not rows


def test_real_environment_two_passes_fill_in_the_versions(authed: Api) -> None:
    pid = make_project(authed)
    first = apply(authed, pid, [IP], data=xml(PASS1)).json()
    assert first["ports_created"] == 6
    before = ports(authed, pid, IP)[(21, "tcp")]["service"]
    assert before["name"] == "ftp" and before["product"] is None  # only a guess from the number

    second = apply(authed, pid, [IP], data=xml(PASS2)).json()
    assert (second["hosts_created"], second["ports_created"], second["ports_updated"]) == (0, 0, 6)
    after = ports(authed, pid, IP)
    assert after[(21, "tcp")]["service"]["product"] == "vsftpd"
    assert after[(80, "tcp")]["service"]["version"] == "2.2.8"
    assert len(hosts(authed, pid)) == 1


def test_a_later_all_ports_pass_does_not_erase_the_versions(authed: Api) -> None:
    pid = make_project(authed)
    apply(authed, pid, [IP], data=xml(PASS2))
    again = apply(authed, pid, [IP], data=xml(PASS1)).json()
    assert again["ports_updated"] == 0 and again["ports_unchanged"] == 6
    assert ports(authed, pid, IP)[(21, "tcp")]["service"]["version"] == "2.3.4"


def test_udp_scan_adds_udp_ports_to_the_same_host(authed: Api) -> None:
    pid = make_project(authed)
    apply(authed, pid, [IP], data=xml(LAB))
    r = apply(authed, pid, [IP], data=xml(UDP)).json()
    assert (r["hosts_created"], r["ports_created"]) == (0, 4)
    rows = ports(authed, pid, IP)
    assert len(hosts(authed, pid)) == 1 and len(rows) == 10
    assert rows[(161, "udp")]["state"] == "open"
    assert rows[(161, "udp")]["service"]["name"] == "snmp"
    assert rows[(69, "udp")]["state"] == "filtered"  # open|filtered
    assert rows[(21, "tcp")]["state"] == "open"  # the TCP side is untouched


def test_list_of_ips_previews_and_imports_all_or_a_subset(authed: Api) -> None:
    pid = make_project(authed)
    data = xml(LIST)
    pv = preview(authed, pid, data).json()
    assert [h["address"] for h in pv["hosts"]] == ["1.1.1.1", "2.2.2.2", "3.3.3.3"]
    assert [h["ports_total"] for h in pv["hosts"]] == [2, 2, 0]

    some = apply(authed, pid, ["2.2.2.2"], data=data).json()
    assert (some["hosts_created"], some["ports_created"]) == (1, 2)
    rows = ports(authed, pid, "2.2.2.2")
    assert rows[(443, "tcp")]["service"]["name"] == "https"  # http over ssl
    assert rows[(8080, "tcp")]["service"]["name"] == "http-proxy"  # new port: Nmap's guess is kept

    rest = apply(authed, pid, ["1.1.1.1", "2.2.2.2", "3.3.3.3"], data=data).json()
    assert (rest["hosts_created"], rest["ports_created"], rest["ports_unchanged"]) == (2, 2, 2)
    assert {h["ip_address"] for h in hosts(authed, pid)} == {"1.1.1.1", "2.2.2.2", "3.3.3.3"}
    assert ports(authed, pid, "3.3.3.3") == {}  # a host with nothing open is still recorded


def test_scope_warning_for_the_ips_of_a_list(authed: Api) -> None:
    pid = make_project(authed)
    authed.post(f"/api/projects/{pid}/targets", json={"type": "cidr", "value": "2.2.2.0/24"})
    pv = {h["address"]: h["in_scope"] for h in preview(authed, pid, xml(LIST)).json()["hosts"]}
    assert pv == {"1.1.1.1": False, "2.2.2.2": True, "3.3.3.3": False}


def test_network_discovery_creates_hosts_without_ports_and_scans_complete_them(authed: Api) -> None:
    pid = make_project(authed)
    r = apply(
        authed, pid, ["192.168.1.1", "192.168.1.10", "192.168.1.20", "192.168.1.30"], data=xml(SN)
    )
    assert (
        r.status_code == 200 and r.json()["hosts_created"] == 4 and r.json()["ports_created"] == 0
    )
    by_ip = {h["ip_address"]: h for h in hosts(authed, pid)}
    assert (
        by_ip["192.168.1.1"]["hostname"] == "router.lan"
        and by_ip["192.168.1.1"]["name"] == "router.lan"
    )
    assert (
        by_ip["192.168.1.20"]["hostname"] is None
        and by_ip["192.168.1.20"]["name"] == "192.168.1.20"
    )

    follow_up = xml(LAB).replace(IP.encode(), b"192.168.1.10")
    r = apply(authed, pid, ["192.168.1.10"], data=follow_up).json()
    assert r["hosts_created"] == 0 and r["ports_created"] == 6
    assert len(hosts(authed, pid)) == 4  # completed the discovered host instead of duplicating it
    assert by_ip["192.168.1.10"]["hostname"] == "pc-dell.lan"
