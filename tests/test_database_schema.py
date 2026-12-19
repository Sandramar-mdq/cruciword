from __future__ import annotations

from pathlib import Path

import pytest
from alembic.config import Config
from sqlalchemy import UniqueConstraint, create_engine
from sqlalchemy import inspect as sa_inspect

import app.db.database as db_module
import database
from alembic import command
from models import (
    AccountType,
    Classroom,
    ClassroomStatus,
    Level,
    Puzzle,
    PuzzleWord,
    User,
    UserPracticeState,
    UserProgress,
    UserRole,
    Word,
    WordList,
)

ROOT = Path(__file__).resolve().parents[1]
EXPECTED_TABLES = {
    "users",
    "classrooms",
    "student_classrooms",
    "words",
    "puzzles",
    "puzzle_words",
    "user_progress",
    "user_practice_states",
    "word_lists",
    "word_list_words",
    "classroom_word_lists",
    "pack_feedback",
    "anon_telemetry_events",
    "auth_telemetry_events",
    "teacher_enablement_codes",
}


def test_expected_tables() -> None:
    assert set(database.Base.metadata.tables) == EXPECTED_TABLES


def test_expected_columns() -> None:
    expected = {
        "users": {
            "id",
            "email",
            "hashed_password",
            "role",
            "account_type",
            "created_at",
        },
        "classrooms": {
            "id",
            "teacher_id",
            "name",
            "description",
            "invite_code",
            "status",
            "created_at",
            "updated_at",
        },
        "student_classrooms": {"student_id", "classroom_id", "joined_at"},
        "words": {
            "id",
            "word",
            "translation",
            "level",
            "theme",
            "definition_en",
            "synonym_hint",
            "example",
            "is_power",
            "sponsored_by",
        },
        "puzzles": {
            "id",
            "theme",
            "level",
            "title",
            "rows",
            "cols",
            "classroom_id",
        },
        "puzzle_words": {
            "id",
            "puzzle_id",
            "word_id",
            "answer",
            "clue_text",
            "static_hint",
            "audio_url",
            "number",
            "direction",
            "row",
            "col",
        },
        "user_progress": {
            "id",
            "user_id",
            "puzzle_id",
            "is_completed",
            "score",
            "hints_used",
            "power_badge_earned",
            "retention_score",
            "retention_completed_at",
            "updated_at",
        },
        "user_practice_states": {
            "id",
            "user_id",
            "item_key",
            "source",
            "level",
            "puzzle_id",
            "pack_id",
            "block_id",
            "mini_id",
            "snapshot",
            "updated_at",
        },
        "word_lists": {
            "id",
            "teacher_id",
            "classroom_id",
            "name",
            "description",
            "created_at",
        },
        "word_list_words": {"word_list_id", "word_id"},
        "classroom_word_lists": {"classroom_id", "word_list_id", "assigned_at"},
        "pack_feedback": {
            "id",
            "client_event_id",
            "needs_more_content",
            "suggestion_text",
            "cefr_level",
            "pack_id",
            "created_at",
        },
        "anon_telemetry_events": {
            "id",
            "event_id",
            "anon_session_id",
            "event_type",
            "cefr_level",
            "pack_id",
            "duration_seconds",
            "words_solved",
            "words_total",
            "client_created_at",
            "created_at",
        },
        "auth_telemetry_events": {
            "id",
            "event_id",
            "user_id",
            "user_role",
            "user_context",
            "classroom_id",
            "enrolled_classrooms_count",
            "event_type",
            "cefr_level",
            "pack_id",
            "duration_seconds",
            "words_solved",
            "words_total",
            "client_created_at",
            "created_at",
        },
    }
    for table_name, columns in expected.items():
        assert set(database.Base.metadata.tables[table_name].columns.keys()) == columns


def _ondelete(table_name: str, column_name: str) -> str | None:
    column = database.Base.metadata.tables[table_name].c[column_name]
    return next(iter(column.foreign_keys)).ondelete


def test_foreign_keys_use_cascade() -> None:
    assert _ondelete("classrooms", "teacher_id") == "CASCADE"
    assert _ondelete("puzzles", "classroom_id") == "CASCADE"
    assert _ondelete("puzzle_words", "puzzle_id") == "CASCADE"
    assert _ondelete("puzzle_words", "word_id") == "SET NULL"
    assert _ondelete("student_classrooms", "student_id") == "CASCADE"
    assert _ondelete("student_classrooms", "classroom_id") == "CASCADE"
    assert _ondelete("user_progress", "user_id") == "CASCADE"
    assert _ondelete("user_progress", "puzzle_id") == "CASCADE"
    assert _ondelete("user_practice_states", "user_id") == "CASCADE"
    assert _ondelete("user_practice_states", "puzzle_id") == "CASCADE"
    assert _ondelete("word_lists", "teacher_id") == "CASCADE"
    assert _ondelete("word_lists", "classroom_id") == "CASCADE"
    assert _ondelete("classroom_word_lists", "classroom_id") == "CASCADE"
    assert _ondelete("classroom_word_lists", "word_list_id") == "CASCADE"
    assert _ondelete("auth_telemetry_events", "user_id") == "CASCADE"
    assert _ondelete("auth_telemetry_events", "classroom_id") == "SET NULL"


def test_relationships_are_configured() -> None:
    assert {
        "classrooms_taught",
        "classrooms_enrolled",
        "word_lists",
        "progress",
        "practice_states",
    } <= set(sa_inspect(User).relationships.keys())
    assert {"teacher", "students", "puzzles", "word_lists", "assigned_word_lists"} <= set(
        sa_inspect(Classroom).relationships.keys()
    )
    assert {"classroom", "puzzle_words", "progress"} <= set(
        sa_inspect(Puzzle).relationships.keys()
    )
    assert {"puzzle", "word"} <= set(sa_inspect(PuzzleWord).relationships.keys())
    assert {"user", "puzzle"} <= set(sa_inspect(UserProgress).relationships.keys())
    assert {"user", "puzzle"} <= set(
        sa_inspect(UserPracticeState).relationships.keys()
    )
    assert set(sa_inspect(Word).relationships.keys()) == {"word_lists"}
    assert {"teacher", "classroom", "words", "assigned_classrooms"} <= set(
        sa_inspect(WordList).relationships.keys()
    )


def test_relational_grid_columns_and_progress_uniqueness() -> None:
    assert {"rows", "cols"} <= set(Puzzle.__table__.c.keys())
    assert any(
        isinstance(constraint, UniqueConstraint)
        and set(constraint.columns.keys()) == {"user_id", "puzzle_id"}
        for constraint in UserProgress.__table__.constraints
    )
    assert any(
        isinstance(constraint, UniqueConstraint)
        and set(constraint.columns.keys()) == {"puzzle_id", "number", "direction"}
        for constraint in PuzzleWord.__table__.constraints
    )


def test_seed_idempotency_constraints() -> None:
    assert any(
        isinstance(constraint, UniqueConstraint)
        and set(constraint.columns.keys()) == {"word", "level"}
        for constraint in Word.__table__.constraints
    )
    assert any(
        isinstance(constraint, UniqueConstraint)
        and set(constraint.columns.keys()) == {"title", "level"}
        for constraint in Puzzle.__table__.constraints
    )


def test_enum_values() -> None:
    assert [member.value for member in Level] == ["A1", "A2", "B1", "B2", "C1"]
    assert [member.value for member in UserRole] == ["student", "teacher", "admin"]
    assert [member.value for member in AccountType] == [
        "free",
        "premium",
        "institutional",
    ]
    assert [member.value for member in ClassroomStatus] == ["active", "archived"]


def test_initial_migration_applies_and_reverts(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    db_url = "sqlite:///" + (tmp_path / "cruciword.db").as_posix()
    monkeypatch.setattr(db_module, "DATABASE_URL", db_url)
    config = Config(str(ROOT / "alembic.ini"))

    command.upgrade(config, "head")
    engine = create_engine(db_url)
    try:
        assert EXPECTED_TABLES <= set(sa_inspect(engine).get_table_names())
    finally:
        engine.dispose()

    command.downgrade(config, "base")
    engine = create_engine(db_url)
    try:
        assert EXPECTED_TABLES.isdisjoint(sa_inspect(engine).get_table_names())
    finally:
        engine.dispose()
