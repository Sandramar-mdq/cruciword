"""add teacher enablement codes

Revision ID: e3b4c5d6f7a8
Revises: d1e2f3a4b5c6
Create Date: 2026-12-14 00:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "e3b4c5d6f7a8"
down_revision: str | Sequence[str] | None = "d1e2f3a4b5c6"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    op.create_table(
        "teacher_enablement_codes",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("code", sa.String(length=32), nullable=False),
        sa.Column("created_by_admin_id", sa.Integer(), nullable=False),
        sa.Column("redeemed_by_user_id", sa.Integer(), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("redeemed_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("revoked_at", sa.DateTime(timezone=True), nullable=True),
        sa.ForeignKeyConstraint(["created_by_admin_id"], ["users.id"], name="fk_teacher_enablement_codes_created_by_admin_id_users", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["redeemed_by_user_id"], ["users.id"], name="fk_teacher_enablement_codes_redeemed_by_user_id_users", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_teacher_enablement_codes"),
        sa.UniqueConstraint("code", name="uq_teacher_enablement_codes_code"),
    )
    op.create_index("ix_teacher_enablement_codes_code", "teacher_enablement_codes", ["code"], unique=False)
    op.create_index("ix_teacher_enablement_codes_created_by_admin_id", "teacher_enablement_codes", ["created_by_admin_id"], unique=False)
    op.create_index("ix_teacher_enablement_codes_redeemed_by_user_id", "teacher_enablement_codes", ["redeemed_by_user_id"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_teacher_enablement_codes_redeemed_by_user_id", table_name="teacher_enablement_codes")
    op.drop_index("ix_teacher_enablement_codes_created_by_admin_id", table_name="teacher_enablement_codes")
    op.drop_index("ix_teacher_enablement_codes_code", table_name="teacher_enablement_codes")
    op.drop_table("teacher_enablement_codes")
