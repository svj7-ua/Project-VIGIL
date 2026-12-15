"""Nmap XML (``-oX``) -> plain data. No database, no HTTP.

The file comes from outside, so it is parsed with ``defusedxml`` (no DTDs, entities or external
references) and every value is trimmed to what the models can hold. VIGIL only reads this file:
it never runs Nmap.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import UTC, datetime
from xml.etree.ElementTree import Element, ParseError

from defusedxml import DefusedXmlException
from defusedxml.ElementTree import fromstring

from app.core.errors import ValidationFailedError
from app.shared.enums import HostStatus, PortProtocol, PortState
from app.shared.validators import normalize_hostname, normalize_ip

MAX_HOSTS = 2_048
MAX_PORTS = 20_000
_SHORT = 128
# Real Nmap output starts with this bare declaration (no internal subset, nothing external). It
# is harmless, so it is dropped; any other DOCTYPE (entities, SYSTEM ids...) is still refused.
_NMAP_DOCTYPE = re.compile(rb"<!DOCTYPE\s+nmaprun\s*>")
_EXTRA = 500

_STATES = {
    "open": PortState.OPEN,
    "closed": PortState.CLOSED,
    "filtered": PortState.FILTERED,
    "open|filtered": PortState.FILTERED,
    "closed|filtered": PortState.FILTERED,
    "unfiltered": PortState.UNKNOWN,
}


@dataclass(frozen=True)
class ParsedPort:
    number: int
    protocol: PortProtocol
    state: PortState
    service_name: str | None = None
    product: str | None = None
    version: str | None = None
    extra_info: str | None = None
    #: Nmap only guessed the service from the port number (``method="table"``).
    guessed: bool = False


@dataclass
class ParsedHost:
    address: str
    hostname: str | None = None
    status: HostStatus = HostStatus.UNKNOWN
    os_name: str | None = None
    scanned_at: datetime | None = None
    ports: list[ParsedPort] = field(default_factory=list)
    skipped_ports: int = 0


@dataclass
class ParsedScan:
    hosts: list[ParsedHost]
    started_at: datetime | None
    skipped_hosts: int = 0


def _clip(value: str | None, limit: int) -> str | None:
    value = (value or "").strip()
    value = "".join(ch for ch in value if ch >= " " or ch in "\t")  # drop control characters
    return value[:limit] or None


def _epoch(value: str | None) -> datetime | None:
    try:
        when = datetime.fromtimestamp(int(value or ""), tz=UTC)
    except (ValueError, OverflowError, OSError):
        return None
    if when.year < 1998:  # Nmap did not exist
        return None
    return min(when, datetime.now(UTC))  # a clock-skewed or forged date never lies in the future


def _hostname(host: Element) -> str | None:
    names = [h for h in host.findall("hostnames/hostname") if h.get("name")]
    names.sort(key=lambda h: h.get("type") != "user")  # a name given on the command line first
    for item in names:
        try:
            return normalize_hostname(item.get("name", ""))
        except ValueError:
            continue
    return None


def _address(host: Element) -> str | None:
    for item in host.findall("address"):
        if item.get("addrtype") in ("ipv4", "ipv6"):
            try:
                # Drop an IPv6 zone id ("fe80::1%eth0"): it is local to the scanning machine.
                return normalize_ip(item.get("addr", "").split("%", 1)[0])
            except ValueError:
                continue
    return None


def _os_name(host: Element) -> str | None:
    best: tuple[int, str] | None = None
    for match in host.findall("os/osmatch"):
        try:
            accuracy = int(match.get("accuracy", "0"))
        except ValueError:
            accuracy = 0
        name = _clip(match.get("name"), _SHORT)
        if name and (best is None or accuracy > best[0]):
            best = (accuracy, name)
    return best[1] if best else None


def _port(item: Element) -> ParsedPort | None:
    try:
        number = int(item.get("portid", ""))
        protocol = PortProtocol(item.get("protocol", ""))
    except ValueError:
        return None  # sctp, ip and anything we do not model
    if not 1 <= number <= 65535:
        return None
    state_el = item.find("state")
    state = _STATES.get(state_el.get("state", "") if state_el is not None else "")
    if state is None:
        return None
    service = item.find("service")
    if service is None:
        return ParsedPort(number, protocol, state)
    name = _clip(service.get("name"), _SHORT)
    if name == "http" and service.get("tunnel") == "ssl":
        name = "https"
    return ParsedPort(
        number,
        protocol,
        state,
        service_name=name,
        guessed=service.get("method") == "table",
        product=_clip(service.get("product"), _SHORT),
        version=_clip(service.get("version"), _SHORT),
        extra_info=_clip(service.get("extrainfo"), _EXTRA),
    )


def parse_nmap_xml(data: bytes) -> ParsedScan:
    try:
        root = fromstring(_NMAP_DOCTYPE.sub(b"", data, count=1), forbid_dtd=True)
    except DefusedXmlException as exc:  # DTD, entities, external references
        raise ValidationFailedError("import.invalid_xml") from exc
    except (ParseError, ValueError) as exc:
        raise ValidationFailedError("import.invalid_xml") from exc
    if root.tag != "nmaprun" or root.get("scanner") != "nmap":
        raise ValidationFailedError("import.not_nmap")

    raw_hosts = root.findall("host")
    if len(raw_hosts) > MAX_HOSTS:
        raise ValidationFailedError("import.too_large")

    hosts: dict[str, ParsedHost] = {}
    skipped_hosts = 0
    total_ports = 0
    for raw in raw_hosts:
        address = _address(raw)
        if address is None:  # e.g. only a MAC address
            skipped_hosts += 1
            continue
        status_el = raw.find("status")
        state = status_el.get("state") if status_el is not None else None
        host = hosts.setdefault(address, ParsedHost(address=address))
        host.hostname = host.hostname or _hostname(raw)
        host.status = HostStatus(state) if state in ("up", "down") else host.status
        host.os_name = host.os_name or _os_name(raw)
        host.scanned_at = host.scanned_at or _epoch(raw.get("starttime"))
        known = {(p.number, p.protocol) for p in host.ports}
        for item in raw.findall("ports/port"):
            total_ports += 1
            if total_ports > MAX_PORTS:
                raise ValidationFailedError("import.too_large")
            port = _port(item)
            if port is None:
                host.skipped_ports += 1
            elif (port.number, port.protocol) not in known:
                known.add((port.number, port.protocol))
                host.ports.append(port)
    return ParsedScan(list(hosts.values()), _epoch(root.get("start")), skipped_hosts)
