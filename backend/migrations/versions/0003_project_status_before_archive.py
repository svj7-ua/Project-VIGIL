"""projects.status_before_archive: remember the status an archived project came from

Revision ID: 0003
Revises: 0002
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0003"
down_revision: str | None = "0002"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # Plain ALTER TABLE, not batch_alter_table: on SQLite a batch rebuilds the table (DROP TABLE),
    # which with foreign keys ON cascades and deletes every project's data.
    op.add_column(
        "projects", sa.Column("status_before_archive", sa.String(length=32), nullable=True)
    )


def downgrade() -> None:
    op.drop_column("projects", "status_before_archive")
