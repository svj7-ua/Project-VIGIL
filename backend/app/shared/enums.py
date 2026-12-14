"""Domain enumerations.

Values are stable, language-neutral codes stored in the database and sent over the API.
The frontend translates them (e.g. ``severity.critical`` -> "Crítica" / "Critical").
"""

from __future__ import annotations

from enum import StrEnum


class Locale(StrEnum):
    ES_ES = "es-ES"
    EN = "en"


class Theme(StrEnum):
    DARK = "dark"
    LIGHT = "light"


class ProjectStatus(StrEnum):
    PLANNING = "planning"
    ACTIVE = "active"
    COMPLETED = "completed"
    ARCHIVED = "archived"


class ProjectRole(StrEnum):
    OWNER = "owner"
    EDITOR = "editor"
    VIEWER = "viewer"


class TargetType(StrEnum):
    IPV4 = "ipv4"
    IPV6 = "ipv6"
    DOMAIN = "domain"
    HOSTNAME = "hostname"
    CIDR = "cidr"
    URL = "url"


class HostStatus(StrEnum):
    UP = "up"
    DOWN = "down"
    UNKNOWN = "unknown"


class PortProtocol(StrEnum):
    TCP = "tcp"
    UDP = "udp"


class PortState(StrEnum):
    OPEN = "open"
    CLOSED = "closed"
    FILTERED = "filtered"
    UNKNOWN = "unknown"


class ObservationSource(StrEnum):
    MANUAL = "manual"
    IMPORT = "import"


class Severity(StrEnum):
    CRITICAL = "critical"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    INFO = "info"


class VulnerabilityStatus(StrEnum):
    OPEN = "open"
    CONFIRMED = "confirmed"
    ACCEPTED_RISK = "accepted_risk"
    REMEDIATED = "remediated"
    FALSE_POSITIVE = "false_positive"


# A vulnerability that is neither fixed nor discarded: what dashboards count as "active".
INACTIVE_VULNERABILITY_STATUSES = (
    VulnerabilityStatus.REMEDIATED,
    VulnerabilityStatus.FALSE_POSITIVE,
)


class FindingStatus(StrEnum):
    DRAFT = "draft"
    OPEN = "open"
    CONFIRMED = "confirmed"
    ACCEPTED_RISK = "accepted_risk"
    REMEDIATED = "remediated"
    FALSE_POSITIVE = "false_positive"


class EvidenceKind(StrEnum):
    TEXT = "text"
    IMAGE = "image"
    FILE = "file"
