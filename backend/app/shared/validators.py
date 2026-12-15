"""Input validators and normalisers shared by several modules.

They raise ``ValueError`` carrying a stable error code; services translate it into a
``ValidationFailedError`` so the frontend can show a localised message.
"""

from __future__ import annotations

import ipaddress
import re
from urllib.parse import urlsplit

from app.shared.enums import TargetType

_LABEL = r"(?!-)[a-z0-9-]{1,63}(?<!-)"
_HOSTNAME_RE = re.compile(rf"^{_LABEL}(\.{_LABEL})*$")
_DOMAIN_RE = re.compile(rf"^{_LABEL}(\.{_LABEL})+$")
_CVE_RE = re.compile(r"^CVE-[0-9]{4}-[0-9]{4,10}$")  # ASCII digits only
_CWE_RE = re.compile(r"^CWE-\d{1,5}$")

MAX_HOSTNAME_LENGTH = 253
MAX_URL_LENGTH = 2048


def normalize_ip(value: str) -> str:
    """Return the canonical form of an IPv4/IPv6 address."""
    try:
        return str(ipaddress.ip_address(value.strip()))
    except ValueError as exc:
        raise ValueError("validation.ip_invalid") from exc


def _is_ip_like(name: str) -> bool:
    """True for IP literals and for dotted names whose last label is numeric (e.g. ``1.2.3``).

    The last label of a real DNS name is never all digits (RFC 3696), so such strings are
    IP addresses or typos, not domains/hostnames.
    """
    try:
        ipaddress.ip_address(name)
        return True
    except ValueError:
        return "." in name and name.rsplit(".", 1)[-1].isdigit()


def normalize_hostname(value: str) -> str:
    host = value.strip().lower().rstrip(".")
    if (
        not host
        or len(host) > MAX_HOSTNAME_LENGTH
        or not _HOSTNAME_RE.match(host)
        or _is_ip_like(host)
    ):
        raise ValueError("validation.hostname_invalid")
    return host


def normalize_domain(value: str) -> str:
    domain = value.strip().lower().rstrip(".")
    if len(domain) > MAX_HOSTNAME_LENGTH or not _DOMAIN_RE.match(domain) or _is_ip_like(domain):
        raise ValueError("validation.domain_invalid")
    return domain


def normalize_cidr(value: str) -> str:
    try:
        return str(ipaddress.ip_network(value.strip(), strict=False))
    except ValueError as exc:
        raise ValueError("validation.cidr_invalid") from exc


def normalize_url(value: str) -> str:
    url = value.strip()
    if len(url) > MAX_URL_LENGTH:
        raise ValueError("validation.url_invalid")
    try:
        parts = urlsplit(url)
        host = parts.hostname
        parts.port  # noqa: B018  (raises ValueError when the port is not numeric/in range)
    except ValueError as exc:
        raise ValueError("validation.url_invalid") from exc
    if parts.scheme.lower() not in {"http", "https"} or not host:
        raise ValueError("validation.url_invalid")
    return url


_NORMALIZERS = {
    TargetType.IPV4: lambda v: _require_version(normalize_ip(v), 4),
    TargetType.IPV6: lambda v: _require_version(normalize_ip(v), 6),
    TargetType.DOMAIN: normalize_domain,
    TargetType.HOSTNAME: normalize_hostname,
    TargetType.CIDR: normalize_cidr,
    TargetType.URL: normalize_url,
}


def _require_version(ip: str, version: int) -> str:
    if ipaddress.ip_address(ip).version != version:
        raise ValueError("validation.ip_version_mismatch")
    return ip


def normalize_target(target_type: TargetType, value: str) -> str:
    """Validate ``value`` against ``target_type`` and return its normalised form."""
    return _NORMALIZERS[target_type](value)


def normalize_cve(value: str) -> str:
    cve = value.strip().upper()
    if not _CVE_RE.match(cve):
        raise ValueError("validation.cve_invalid")
    return cve


_DANGEROUS_SCHEMES = ("javascript:", "data:", "vbscript:", "file:")


def safe_reference(value: str) -> str:
    """A reference is free text or a URL; reject schemes a browser would execute or load."""
    # Browsers ignore whitespace/control characters inside a scheme ("java\tscript:").
    compact = re.sub(r"[\s\x00-\x1f]", "", value).lower()
    if compact.startswith(_DANGEROUS_SCHEMES):
        raise ValueError("reference.invalid_scheme")
    return value


def normalize_cwe(value: str) -> str:
    cwe = value.strip().upper()
    if not _CWE_RE.match(cwe):
        raise ValueError("validation.cwe_invalid")
    return cwe
