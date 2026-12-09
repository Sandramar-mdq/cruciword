"""add_pack_feedback

Revision ID: b7c8d9e0f1a2
Revises: 8f3d2a1c7b90
Create Date: 2026-12-09 00:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "b7c8d9e0f1a2"
down_revision: str | Sequence[str] | None = "8f3d2a1c7b90"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "pack_feedback",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("client_event_id", sa.String(length=64), nullable=False),
        sa.Column("needs_more_content", sa.Boolean(), nullable=False),
        sa.Column("suggestion_text", sa.String(length=280), nullable=True),
        sa.Column("cefr_level", sa.String(length=8), nullable=True),
        sa.Column("pack_id", sa.String(length=64), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_pack_feedback"),
        sa.UniqueConstraint("client_event_id", name="uq_pack_feedback_client_event_id"),
    )
    op.create_index("ix_pack_feedback_client_event_id", "pack_feedback", ["client_event_id"], unique=False)
    op.create_index("ix_pack_feedback_created_at", "pack_feedback", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_pack_feedback_created_at", table_name="pack_feedback")
    op.drop_index("ix_pack_feedback_client_event_id", table_name="pack_feedback")
    op.drop_table("pack_feedback")
