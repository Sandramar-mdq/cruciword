from __future__ import annotations

from pathlib import Path

import pytest
import sqlalchemy as sa
from alembic.config import Config
from sqlalchemy import create_engine

import app.db.database as db_module
from alembic import command

ROOT = Path(__file__).resolve().parents[1]
LEGACY_REVISION = "0f96dbe43d20"
NEW_REVISION = "7c1f4a9b2d30"


def _legacy_grid_data() -> dict[str, object]:
    return {
        "grid_size": {"rows": 5, "cols": 5},
        "blocked_cells": [[row, col] for row in range(1, 5) for col in range(5)],
        "clues": [
            {
                "number": 1,
                "direction": "across",
                "clue_text": "Fruit",
                "static_hint": "red fruit",
                "audio_url": None,
                "length": 5,
            }
        ],
        "placements": [
            {
                "clue_key": "1_across",
                "row": 0,
                "col": 0,
                "direction": "across",
            }
        ],
        "solutions": {"1_across": "APPLE"},
    }


def test_migration_backfills_relational_grid_and_restores_legacy_json(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    db_url = "sqlite:///" + (tmp_path / "cruciword-grid.db").as_posix()
    monkeypatch.setattr(db_module, "DATABASE_URL", db_url)
    config = Config(str(ROOT / "alembic.ini"))

    command.upgrade(config, LEGACY_REVISION)
    engine = create_engine(db_url)
    try:
        metadata = sa.MetaData()
        words = sa.Table("words", metadata, autoload_with=engine)
        puzzles = sa.Table("puzzles", metadata, autoload_with=engine)
        with engine.begin() as connection:
            word_id = connection.execute(
                words.insert().values(
                    word="APPLE",
                    translation="manzana",
                    level="A1",
                    theme="Daily life",
                    definition_en="A round fruit that grows on a tree.",
                )
            ).inserted_primary_key[0]
            puzzle_id = connection.execute(
                puzzles.insert().values(
                    theme="Daily life",
                    level="A1",
                    title="Legacy A1",
                    grid_data=_legacy_grid_data(),
                )
            ).inserted_primary_key[0]
    finally:
        engine.dispose()

    command.upgrade(config, NEW_REVISION)
    engine = create_engine(db_url)
    try:
        inspector = sa.inspect(engine)
        assert "grid_data" not in {
            column["name"] for column in inspector.get_columns("puzzles")
        }
        assert {"rows", "cols"} <= {
            column["name"] for column in inspector.get_columns("puzzles")
        }
        assert "puzzle_words" in inspector.get_table_names()

        puzzle_words = sa.table(
            "puzzle_words",
            sa.column("puzzle_id", sa.Integer()),
            sa.column("word_id", sa.Integer()),
            sa.column("answer", sa.String()),
            sa.column("clue_text", sa.Text()),
            sa.column("number", sa.Integer()),
            sa.column("direction", sa.String()),
            sa.column("row", sa.Integer()),
            sa.column("col", sa.Integer()),
        )
        with engine.connect() as connection:
            row = connection.execute(
                sa.select(puzzle_words).where(
                    puzzle_words.c.puzzle_id == puzzle_id
                )
            ).mappings().one()
            puzzle = connection.execute(
                sa.text("SELECT rows, cols FROM puzzles WHERE id = :id"),
                {"id": puzzle_id},
            ).mappings().one()

        assert row["answer"] == "APPLE"
        assert row["word_id"] == word_id
        assert row["clue_text"] == "Fruit"
        assert row["number"] == 1
        assert row["direction"] == "across"
        assert (row["row"], row["col"]) == (0, 0)
        assert (puzzle["rows"], puzzle["cols"]) == (5, 5)
    finally:
        engine.dispose()

    command.downgrade(config, LEGACY_REVISION)
    engine = create_engine(db_url)
    try:
        inspector = sa.inspect(engine)
        assert "puzzle_words" not in inspector.get_table_names()
        assert "grid_data" in {
            column["name"] for column in inspector.get_columns("puzzles")
        }
        assert {"rows", "cols"}.isdisjoint(
            {column["name"] for column in inspector.get_columns("puzzles")}
        )
        metadata = sa.MetaData()
        puzzles = sa.Table("puzzles", metadata, autoload_with=engine)
        with engine.connect() as connection:
            grid_data = connection.execute(
                sa.select(puzzles.c.grid_data).where(puzzles.c.id == puzzle_id)
            ).scalar_one()
        assert isinstance(grid_data, dict)
        assert grid_data["solutions"] == {"1_across": "APPLE"}
        assert grid_data["placements"][0]["clue_key"] == "1_across"
        assert grid_data["clues"][0]["length"] == 5
    finally:
        engine.dispose()
