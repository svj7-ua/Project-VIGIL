"""Is an address inside the project's authorised scope? (a warning, never a block)"""

from __future__ import annotations

import ipaddress
from collections.abc import Iterable

from app.modules.targets.models import Target
from app.shared.enums import TargetType


def in_scope(address: str, hostname: str | None, targets: Iterable[Target]) -> bool | None:
    """True/False against the in-scope targets, or None when there are none to compare with."""
    candidates = [t for t in targets if t.in_scope]
    if not candidates:
        return None
    ip = ipaddress.ip_address(address)
    for target in candidates:
        try:
            if target.type in (TargetType.IPV4, TargetType.IPV6):
                if ip == ipaddress.ip_address(target.value):
                    return True
            elif target.type is TargetType.CIDR:
                if ip.version == ipaddress.ip_network(target.value).version and ip in (
                    ipaddress.ip_network(target.value)
                ):
                    return True
            elif target.type in (TargetType.DOMAIN, TargetType.HOSTNAME) and hostname:
                value = target.value.lower()
                if hostname == value or hostname.endswith("." + value):
                    return True
        except ValueError:
            continue
    return False
