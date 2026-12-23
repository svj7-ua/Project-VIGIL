"""CTF mode: machine details on projects, flags, journal entries in/out of the walkthrough

Revision ID: 0006
Revises: 0005

Additive. Plain ALTER TABLE ADD COLUMN with server defaults (see 0003: a SQLite table rebuild
would cascade-delete child rows), plus the new ``ctf_flags`` table.
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

import app.core.database

revision: str = "0006"
down_revision: str | None = "0005"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UTC = app.core.database.UTCDateTime(timezone=True)
FALSE = sa.text("0")
TRUE = sa.text("1")
EMPTY = sa.text("''")


def upgrade() -> None:
    op.add_column(
        "projects", sa.Column("is_ctf", sa.Boolean(), nullable=False, server_default=FALSE)
    )
    op.add_column("projects", sa.Column("ctf_platform", sa.String(length=64), nullable=True))
    op.add_column("projects", sa.Column("ctf_difficulty", sa.String(length=16), nullable=True))
    op.add_column("projects", sa.Column("ctf_os", sa.String(length=32), nullable=True))
    op.add_column("projects", sa.Column("ctf_author", sa.String(length=200), nullable=True))
    for col in ("synopsis", "skills_required", "skills_learned"):
        op.add_column("projects", sa.Column(col, sa.Text(), nullable=False, server_default=EMPTY))
    op.add_column(
        "journal_entries",
        sa.Column("in_report", sa.Boolean(), nullable=False, server_default=TRUE),
    )

    op.create_table(
        "ctf_flags",
        sa.Column("project_id", sa.Uuid(), nullable=False),
        sa.Column("kind", sa.String(length=16), nullable=False),
        sa.Column("name", sa.String(length=120), nullable=False),
        sa.Column("value", sa.String(length=500), nullable=False),
        sa.Column("captured_at", UTC, nullable=False),
        sa.Column("location", sa.String(length=500), nullable=False),
        sa.Column("method", sa.Text(), nullable=False),
        sa.Column("target_label", sa.String(length=255), nullable=True),
        sa.Column("host_id", sa.Uuid(), nullable=True),
        sa.Column("journal_entry_id", sa.Uuid(), nullable=True),
        sa.Column("id", sa.Uuid(), nullable=False),
        sa.Column("created_at", UTC, nullable=False),
        sa.Column("updated_at", UTC, nullable=False),
        sa.ForeignKeyConstraint(
            ["project_id"],
            ["projects.id"],
            name=op.f("fk_ctf_flags_project_id_projects"),
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["host_id"], ["hosts.id"], name=op.f("fk_ctf_flags_host_id_hosts"), ondelete="SET NULL"
        ),
        sa.ForeignKeyConstraint(
            ["journal_entry_id"],
            ["journal_entries.id"],
            name=op.f("fk_ctf_flags_journal_entry_id_journal_entries"),
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id", name=op.f("pk_ctf_flags")),
    )
    for col in ("project_id", "host_id", "journal_entry_id"):
        op.create_index(op.f(f"ix_ctf_flags_{col}"), "ctf_flags", [col])


def downgrade() -> None:
    for col in ("project_id", "host_id", "journal_entry_id"):
        op.drop_index(op.f(f"ix_ctf_flags_{col}"), table_name="ctf_flags")
    op.drop_table("ctf_flags")
    op.drop_column("journal_entries", "in_report")
    for col in (
        "skills_learned",
        "skills_required",
        "synopsis",
        "ctf_author",
        "ctf_os",
        "ctf_difficulty",
        "ctf_platform",
        "is_ctf",
    ):
        op.drop_column("projects", col)
