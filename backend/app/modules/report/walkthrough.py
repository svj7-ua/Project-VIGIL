"""Walkthrough report data: the tester's process on a machine, in the order it happened.

Shaped after public CTF write-ups (synopsis, skills, enumeration, foothold, privilege
escalation, flags). The browser renders it (Markdown, screenshots) and prints it to PDF.
"""

from __future__ import annotations

import uuid
from datetime import datetime

from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.modules.credentials.models import Credential
from app.modules.credentials.schemas import CredentialOut
from app.modules.flags.models import CtfFlag
from app.modules.flags.schemas import FlagOut
from app.modules.hosts.models import Host
from app.modules.journal.models import JournalEntry
from app.modules.journal.schemas import JournalOut
from app.modules.journal.service import _outs as journal_outs
from app.modules.ports.models import Port, Service
from app.modules.projects.schemas import ProjectOut
from app.modules.projects.service import ProjectContext, to_out
from app.shared.enums import PortState

#: Walkthrough section of each built-in journal category. Custom categories go to "notes".
SECTIONS: dict[str, str] = {
    "reconnaissance": "enumeration",
    "enumeration": "enumeration",
    "scanning": "enumeration",
    "vulnerability_assessment": "enumeration",
    "exploitation": "foothold",
    "credential_discovery": "foothold",
    "lateral_movement": "lateral_movement",
    "privilege_escalation": "privilege_escalation",
    "post_exploitation": "post_exploitation",
    "persistence": "post_exploitation",
    "remediation": "notes",
    "other": "notes",
}
ORDER = (
    "enumeration",
    "foothold",
    "lateral_movement",
    "privilege_escalation",
    "post_exploitation",
    "notes",
)


class PortRow(BaseModel):
    number: int
    protocol: str
    state: str
    service: str | None
    product: str | None
    version: str | None


class HostRow(BaseModel):
    id: uuid.UUID
    name: str
    ip_address: str | None
    hostname: str | None
    os_name: str | None
    ports: list[PortRow]


class Section(BaseModel):
    key: str
    entries: list[JournalOut]


class WalkthroughOut(BaseModel):
    project: ProjectOut
    generated_at: datetime
    hosts: list[HostRow]
    sections: list[Section]
    flags: list[FlagOut]
    credentials: list[CredentialOut]
    skipped_entries: int


def build_walkthrough(db: Session, ctx: ProjectContext, now: datetime) -> WalkthroughOut:
    pid = ctx.project.id
    hosts = db.scalars(select(Host).where(Host.project_id == pid).order_by(Host.name)).all()
    port_rows = db.execute(
        select(Port, Service)
        .outerjoin(Service, Service.port_id == Port.id)
        .join(Host, Host.id == Port.host_id)
        .where(Host.project_id == pid, Port.state != PortState.CLOSED)
        .order_by(Port.number)
    ).all()
    ports: dict[uuid.UUID, list[PortRow]] = {}
    for port, service in port_rows:
        ports.setdefault(port.host_id, []).append(
            PortRow(
                number=port.number,
                protocol=port.protocol.value,
                state=port.state.value,
                service=service.name if service else None,
                product=service.product if service else None,
                version=service.version if service else None,
            )
        )

    entries = db.scalars(
        select(JournalEntry)
        .where(JournalEntry.project_id == pid)
        .order_by(JournalEntry.occurred_at, JournalEntry.created_at)
    ).all()
    included = [e for e in entries if e.in_report]
    grouped: dict[str, list[JournalOut]] = {}
    for out in journal_outs(db, included):
        grouped.setdefault(SECTIONS.get(out.category, "notes"), []).append(out)

    flags = db.scalars(
        select(CtfFlag).where(CtfFlag.project_id == pid).order_by(CtfFlag.captured_at)
    ).all()
    creds = db.scalars(
        select(Credential).where(Credential.project_id == pid).order_by(Credential.created_at)
    ).all()

    return WalkthroughOut(
        project=to_out(ctx.project, ctx.role),
        generated_at=now,
        hosts=[
            HostRow(
                id=h.id,
                name=h.name,
                ip_address=h.ip_address,
                hostname=h.hostname,
                os_name=h.os_name,
                ports=ports.get(h.id, []),
            )
            for h in hosts
        ],
        sections=[Section(key=k, entries=grouped[k]) for k in ORDER if grouped.get(k)],
        flags=[FlagOut.model_validate(f) for f in flags],
        credentials=[CredentialOut.model_validate(c) for c in creds],
        skipped_entries=len(entries) - len(included),
    )
