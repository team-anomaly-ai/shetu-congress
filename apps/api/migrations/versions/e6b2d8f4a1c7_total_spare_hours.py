"""total spare hours: a person's newest answer counts for every leave, so answers need a time

Revision ID: e6b2d8f4a1c7
Revises: d5a1c9e7b3f2
Create Date: 2026-12-14 23:30:00

Every existing answer is kept. Its time is taken from the day it was given.
"""

from collections.abc import Sequence
from datetime import UTC, datetime

import sqlalchemy as sa
from alembic import op

revision: str = "e6b2d8f4a1c7"
down_revision: str | Sequence[str] | None = "d5a1c9e7b3f2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.add_column(
        "availability", sa.Column("answered_at", sa.DateTime(timezone=True), nullable=True)
    )
    table = sa.table(
        "availability",
        sa.column("id", sa.String),
        sa.column("answered_on", sa.Date),
        sa.column("answered_at", sa.DateTime(timezone=True)),
    )
    bind = op.get_bind()
    for row in bind.execute(sa.select(table.c.id, table.c.answered_on)).all():
        day = datetime.combine(row.answered_on, datetime.min.time(), tzinfo=UTC)
        bind.execute(table.update().where(table.c.id == row.id).values(answered_at=day))
    # The default is for rolling back: the previous version of the app does not know the column, and
    # its inserts still work on this schema.
    with op.batch_alter_table("availability") as batch:
        batch.alter_column(
            "answered_at",
            existing_type=sa.DateTime(timezone=True),
            nullable=False,
            server_default=sa.func.now(),
        )


def downgrade() -> None:
    with op.batch_alter_table("availability") as batch:
        batch.drop_column("answered_at")
