"""Imports every ORM model so ``Base.metadata`` is complete (used by Alembic and tests)."""

from app.core.database import Base
from app.modules.activity.models import ActivityEvent
from app.modules.audit.models import AuditLogEntry
from app.modules.auth.models import User, UserSession
from app.modules.commands.models import SavedCommand
from app.modules.credentials.models import Credential
from app.modules.findings.models import (
    Attachment,
    Evidence,
    Finding,
    FindingAsset,
    finding_vulnerabilities,
)
from app.modules.flags.models import CtfFlag
from app.modules.hosts.models import Host, Tag, host_tags
from app.modules.journal.models import JournalAttachment, JournalEntry
from app.modules.notes.models import Note
from app.modules.ports.models import Port, PortObservation, Service
from app.modules.projects.models import Project, ProjectMember
from app.modules.targets.models import Target
from app.modules.vulnerabilities.models import Vulnerability

__all__ = [
    "ActivityEvent",
    "Attachment",
    "AuditLogEntry",
    "Base",
    "Credential",
    "CtfFlag",
    "Evidence",
    "Finding",
    "FindingAsset",
    "Host",
    "JournalAttachment",
    "JournalEntry",
    "Note",
    "Port",
    "PortObservation",
    "Project",
    "ProjectMember",
    "SavedCommand",
    "Service",
    "Tag",
    "Target",
    "User",
    "UserSession",
    "Vulnerability",
    "finding_vulnerabilities",
    "host_tags",
]
