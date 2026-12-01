"""add_classroom_status_and_updated_at

Revision ID: 88497a14b8cb
Revises: 9f2a6c1d4b70
Create Date: 2026-11-30 11:32:07.656251

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "88497a14b8cb"
down_revision: str | Sequence[str] | None = "9f2a6c1d4b70"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Añade estado y fecha de actualización a las aulas."""
    with op.batch_alter_table("classrooms", schema=None) as batch_op:
        batch_op.add_column(
            sa.Column(
                "status",
                sa.Enum("active", "archived", name="classroom_status"),
                server_default="active",
                nullable=False,
            )
        )
        batch_op.add_column(
            sa.Column(
                "updated_at",
                sa.DateTime(timezone=True),
                server_default=sa.func.now(),
                nullable=False,
            )
        )


def downgrade() -> None:
    """Quita estado y fecha de actualización de las aulas."""
    with op.batch_alter_table("classrooms", schema=None) as batch_op:
        batch_op.drop_column("updated_at")
        batch_op.drop_column("status")

    bind = op.get_bind()
    if bind.dialect.name == "postgresql":
        sa.Enum(name="classroom_status").drop(bind, checkfirst=True)
