"""add_telemetry_events

Revision ID: d1e2f3a4b5c6
Revises: b7c8d9e0f1a2
Create Date: 2026-12-09 00:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa

from alembic import op

revision: str = "d1e2f3a4b5c6"
down_revision: str | Sequence[str] | None = "b7c8d9e0f1a2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

EVENT_TYPES = "('app_open', 'game_start', 'game_complete', 'game_abandon')"


def upgrade() -> None:
    op.create_table(
        "anon_telemetry_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("event_id", sa.String(length=64), nullable=False),
        sa.Column("anon_session_id", sa.String(length=64), nullable=False),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("cefr_level", sa.String(length=8), nullable=True),
        sa.Column("pack_id", sa.String(length=64), nullable=True),
        sa.Column("duration_seconds", sa.Integer(), nullable=True),
        sa.Column("words_solved", sa.Integer(), nullable=True),
        sa.Column("words_total", sa.Integer(), nullable=True),
        sa.Column("client_created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.PrimaryKeyConstraint("id", name="pk_anon_telemetry_events"),
        sa.UniqueConstraint("event_id", name="uq_anon_telemetry_event_id"),
        sa.CheckConstraint(f"event_type IN {EVENT_TYPES}", name="ck_anon_telemetry_event_type"),
        sa.CheckConstraint("duration_seconds IS NULL OR duration_seconds >= 0", name="ck_anon_telemetry_duration_non_negative"),
        sa.CheckConstraint("words_solved IS NULL OR words_solved >= 0", name="ck_anon_telemetry_words_solved_non_negative"),
        sa.CheckConstraint("words_total IS NULL OR words_total >= 0", name="ck_anon_telemetry_words_total_non_negative"),
    )
    op.create_index("ix_anon_telemetry_events_event_id", "anon_telemetry_events", ["event_id"], unique=False)
    op.create_index("ix_anon_telemetry_events_anon_session_id", "anon_telemetry_events", ["anon_session_id"], unique=False)
    op.create_index("ix_anon_telemetry_events_event_type", "anon_telemetry_events", ["event_type"], unique=False)
    op.create_index("ix_anon_telemetry_events_created_at", "anon_telemetry_events", ["created_at"], unique=False)

    op.create_table(
        "auth_telemetry_events",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("event_id", sa.String(length=64), nullable=False),
        sa.Column("user_id", sa.Integer(), nullable=False),
        sa.Column("user_role", sa.String(length=32), nullable=False),
        sa.Column("user_context", sa.String(length=32), nullable=False),
        sa.Column("classroom_id", sa.Integer(), nullable=True),
        sa.Column("enrolled_classrooms_count", sa.Integer(), server_default="0", nullable=False),
        sa.Column("event_type", sa.String(length=32), nullable=False),
        sa.Column("cefr_level", sa.String(length=8), nullable=True),
        sa.Column("pack_id", sa.String(length=64), nullable=True),
        sa.Column("duration_seconds", sa.Integer(), nullable=True),
        sa.Column("words_solved", sa.Integer(), nullable=True),
        sa.Column("words_total", sa.Integer(), nullable=True),
        sa.Column("client_created_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.ForeignKeyConstraint(["user_id"], ["users.id"], name="fk_auth_telemetry_events_user_id", ondelete="CASCADE"),
        sa.ForeignKeyConstraint(["classroom_id"], ["classrooms.id"], name="fk_auth_telemetry_events_classroom_id", ondelete="SET NULL"),
        sa.PrimaryKeyConstraint("id", name="pk_auth_telemetry_events"),
        sa.UniqueConstraint("event_id", name="uq_auth_telemetry_event_id"),
        sa.CheckConstraint(f"event_type IN {EVENT_TYPES}", name="ck_auth_telemetry_event_type"),
        sa.CheckConstraint("duration_seconds IS NULL OR duration_seconds >= 0", name="ck_auth_telemetry_duration_non_negative"),
        sa.CheckConstraint("words_solved IS NULL OR words_solved >= 0", name="ck_auth_telemetry_words_solved_non_negative"),
        sa.CheckConstraint("words_total IS NULL OR words_total >= 0", name="ck_auth_telemetry_words_total_non_negative"),
        sa.CheckConstraint("enrolled_classrooms_count >= 0", name="ck_auth_telemetry_enrolled_count_non_negative"),
    )
    op.create_index("ix_auth_telemetry_events_event_id", "auth_telemetry_events", ["event_id"], unique=False)
    op.create_index("ix_auth_telemetry_events_user_id", "auth_telemetry_events", ["user_id"], unique=False)
    op.create_index("ix_auth_telemetry_events_classroom_id", "auth_telemetry_events", ["classroom_id"], unique=False)
    op.create_index("ix_auth_telemetry_events_event_type", "auth_telemetry_events", ["event_type"], unique=False)
    op.create_index("ix_auth_telemetry_events_created_at", "auth_telemetry_events", ["created_at"], unique=False)


def downgrade() -> None:
    op.drop_index("ix_auth_telemetry_events_created_at", table_name="auth_telemetry_events")
    op.drop_index("ix_auth_telemetry_events_event_type", table_name="auth_telemetry_events")
    op.drop_index("ix_auth_telemetry_events_classroom_id", table_name="auth_telemetry_events")
    op.drop_index("ix_auth_telemetry_events_user_id", table_name="auth_telemetry_events")
    op.drop_index("ix_auth_telemetry_events_event_id", table_name="auth_telemetry_events")
    op.drop_table("auth_telemetry_events")

    op.drop_index("ix_anon_telemetry_events_created_at", table_name="anon_telemetry_events")
    op.drop_index("ix_anon_telemetry_events_event_type", table_name="anon_telemetry_events")
    op.drop_index("ix_anon_telemetry_events_anon_session_id", table_name="anon_telemetry_events")
    op.drop_index("ix_anon_telemetry_events_event_id", table_name="anon_telemetry_events")
    op.drop_table("anon_telemetry_events")
