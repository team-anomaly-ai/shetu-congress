"""return proposals: a revision and the employee's note on each return decision, one per duty

Revision ID: f1a7c3d9e5b8
Revises: e6b2d8f4a1c7
Create Date: 2026-12-15 00:30:00

"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "f1a7c3d9e5b8"
down_revision: str | Sequence[str] | None = "e6b2d8f4a1c7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    # The app never wrote two decisions for one duty on purpose. Two demo jumps at the same moment
    # could have; such a pair would stop the constraint, so one row of it is kept.
    op.execute(
        "DELETE FROM return_items WHERE id NOT IN "
        "(SELECT MIN(id) FROM return_items GROUP BY leave_id, duty_id)"
    )
    with op.batch_alter_table("return_items") as batch:
        batch.add_column(sa.Column("employee_note", sa.Text(), nullable=False, server_default=""))
        batch.add_column(sa.Column("revision", sa.Integer(), nullable=False, server_default="1"))
        batch.create_unique_constraint("uq_return_items_leave_duty", ["leave_id", "duty_id"])


def downgrade() -> None:
    with op.batch_alter_table("return_items") as batch:
        batch.drop_constraint("uq_return_items_leave_duty", type_="unique")
        batch.drop_column("revision")
        batch.drop_column("employee_note")
