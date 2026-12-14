"""audit_log.username: keep the actor's name after the account is deleted

Revision ID: 0002
Revises: 0001
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0002"
down_revision: str | None = "0001"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("audit_log", schema=None) as batch_op:
        batch_op.add_column(sa.Column("username", sa.String(length=64), nullable=True))
    # Existing entries: fill the name from the account while it still exists.
    op.execute(
        "UPDATE audit_log SET username = "
        "(SELECT username FROM users WHERE users.id = audit_log.user_id) "
        "WHERE user_id IS NOT NULL"
    )


def downgrade() -> None:
    with op.batch_alter_table("audit_log", schema=None) as batch_op:
        batch_op.drop_column("username")
