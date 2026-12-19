"""add word example sentence

Revision ID: f1a2b3c4d5e6
Revises: e3b4c5d6f7a8
Create Date: 2026-12-16 00:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "f1a2b3c4d5e6"
down_revision: str | Sequence[str] | None = "e3b4c5d6f7a8"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    with op.batch_alter_table("words", schema=None) as batch_op:
        batch_op.add_column(sa.Column("example", sa.String(length=500), nullable=True))


def downgrade() -> None:
    with op.batch_alter_table("words", schema=None) as batch_op:
        batch_op.drop_column("example")
