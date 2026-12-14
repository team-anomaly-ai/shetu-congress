"""return proposals: a revision and the employee's note on each return decision, one per duty, and
the simulated day of a demo leave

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


def _merge_copies() -> None:
    """Two demo jumps at the same moment could have written a duty's decision twice. Equal copies
    become one. Two different decisions are a question for a person: a migration cannot know which
    one the employee agreed to, so it stops before it has changed anything."""
    names = [
        "id",
        "leave_id",
        "duty_id",
        "outcome",
        "holder_id",
        "note",
        "employee_agreed",
        "phase_until",
    ]
    items = sa.table("return_items", *(sa.column(n) for n in names))
    bind = op.get_bind()
    first: dict[tuple[str, str], tuple[object, ...]] = {}
    copies: list[str] = []
    conflicts: set[tuple[str, str]] = set()
    for row in bind.execute(sa.select(items).order_by(items.c.id)):
        item_id, leave_id, duty_id, *decision = row
        key = (leave_id, duty_id)
        if key not in first:
            first[key] = tuple(decision)
        elif first[key] == tuple(decision):
            copies.append(item_id)
        else:
            conflicts.add(key)
    if conflicts:
        where = "; ".join(f"leave {leave}, duty {duty}" for leave, duty in sorted(conflicts))
        raise RuntimeError(
            f"return_items holds different decisions for the same duty: {where}. Nothing was "
            "changed. Ask the employee which one stands, delete the other row, then run the "
            "migration again (docs/deployment.md)."
        )
    if copies:
        bind.execute(sa.delete(items).where(items.c.id.in_(copies)))


def upgrade() -> None:
    _merge_copies()
    with op.batch_alter_table("return_items") as batch:
        batch.add_column(sa.Column("employee_note", sa.Text(), nullable=False, server_default=""))
        batch.add_column(sa.Column("revision", sa.Integer(), nullable=False, server_default="1"))
        batch.create_unique_constraint("uq_return_items_leave_duty", ["leave_id", "duty_id"])
    with op.batch_alter_table("leaves") as batch:
        batch.add_column(sa.Column("demo_today", sa.Date(), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("leaves") as batch:
        batch.drop_column("demo_today")
    with op.batch_alter_table("return_items") as batch:
        batch.drop_constraint("uq_return_items_leave_duty", type_="unique")
        batch.drop_column("revision")
        batch.drop_column("employee_note")
