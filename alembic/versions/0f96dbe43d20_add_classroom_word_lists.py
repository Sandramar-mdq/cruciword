"""add classroom word lists

Revision ID: 0f96dbe43d20
Revises: 88497a14b8cb
Create Date: 2026-11-30 12:22:16.600065

"""
from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "0f96dbe43d20"
down_revision: str | Sequence[str] | None = "88497a14b8cb"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Crea la tabla de asignaciones y migra las listas ya vinculadas."""
    op.create_table(
        "classroom_word_lists",
        sa.Column("classroom_id", sa.Integer(), nullable=False),
        sa.Column("word_list_id", sa.Integer(), nullable=False),
        sa.Column(
            "assigned_at",
            sa.DateTime(timezone=True),
            server_default=sa.text("(CURRENT_TIMESTAMP)"),
            nullable=False,
        ),
        sa.ForeignKeyConstraint(
            ["classroom_id"],
            ["classrooms.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["word_list_id"],
            ["word_lists.id"],
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("classroom_id", "word_list_id"),
    )
    op.execute(
        "INSERT INTO classroom_word_lists (classroom_id, word_list_id, assigned_at) "
        "SELECT classroom_id, id, CURRENT_TIMESTAMP FROM word_lists "
        "WHERE classroom_id IS NOT NULL"
    )
    with op.batch_alter_table("classroom_word_lists", schema=None) as batch_op:
        batch_op.create_index(
            batch_op.f("ix_classroom_word_lists_word_list_id"),
            ["word_list_id"],
            unique=False,
        )


def downgrade() -> None:
    """Quita la tabla de asignaciones de listas por aula."""
    with op.batch_alter_table("classroom_word_lists", schema=None) as batch_op:
        batch_op.drop_index(batch_op.f("ix_classroom_word_lists_word_list_id"))

    op.drop_table("classroom_word_lists")
