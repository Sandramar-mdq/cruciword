"""add_user_practice_states

Revision ID: 8f3d2a1c7b90
Revises: 7c1f4a9b2d30
Create Date: 2026-12-07 00:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "8f3d2a1c7b90"
down_revision: str | Sequence[str] | None = "7c1f4a9b2d30"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Guarda el avance de practica por cuenta para retomarlo en otro dispositivo."""
    op.create_table(
        "user_practice_states",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("item_key", sa.String(length=160), nullable=False),
        sa.Column("source", sa.String(length=16), nullable=False),
        sa.Column("level", sa.String(length=8), nullable=True),
        sa.Column("puzzle_id", sa.Integer(), nullable=True),
        sa.Column("pack_id", sa.String(length=64), nullable=True),
        sa.Column("block_id", sa.String(length=64), nullable=True),
        sa.Column("mini_id", sa.String(length=64), nullable=True),
        sa.Column("snapshot", sa.JSON(), nullable=False),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
        sa.CheckConstraint(
            "source IN ('puzzles', 'packs')",
            name="ck_user_practice_state_source",
        ),
        sa.ForeignKeyConstraint(
            ["puzzle_id"],
            ["puzzles.id"],
            name="fk_user_practice_states_puzzle_id_puzzles",
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["user_id"],
            ["users.id"],
            name="fk_user_practice_states_user_id_users",
            ondelete="CASCADE",
        ),
        sa.PrimaryKeyConstraint("id", name="pk_user_practice_states"),
    )
    op.create_index(
        "ix_user_practice_states_item_key",
        "user_practice_states",
        ["item_key"],
        unique=False,
    )
    op.create_index(
        "ix_user_practice_states_puzzle_id",
        "user_practice_states",
        ["puzzle_id"],
        unique=False,
    )
    op.create_index(
        "ix_user_practice_states_user_id",
        "user_practice_states",
        ["user_id"],
        unique=False,
    )


def downgrade() -> None:
    """Elimina el avance sincronizado de practica."""
    op.drop_index(
        "ix_user_practice_states_user_id",
        table_name="user_practice_states",
    )
    op.drop_index(
        "ix_user_practice_states_puzzle_id",
        table_name="user_practice_states",
    )
    op.drop_index(
        "ix_user_practice_states_item_key",
        table_name="user_practice_states",
    )
    op.drop_table("user_practice_states")
