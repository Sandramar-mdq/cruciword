"""relational_puzzle_grids

Revision ID: 7c1f4a9b2d30
Revises: 0f96dbe43d20
Create Date: 2026-12-01 00:00:00.000000
"""

from __future__ import annotations

import json
from collections.abc import Sequence
from typing import Any

import sqlalchemy as sa

from alembic import op

revision: str = "7c1f4a9b2d30"
down_revision: str | Sequence[str] | None = "0f96dbe43d20"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

puzzle_direction = sa.Enum("across", "down", name="puzzle_direction")

puzzles_table = sa.table(
    "puzzles",
    sa.column("id", sa.Integer()),
    sa.column("title", sa.String()),
    sa.column("level", sa.String()),
    sa.column("rows", sa.Integer()),
    sa.column("cols", sa.Integer()),
    sa.column("grid_data", sa.JSON()),
)

words_table = sa.table(
    "words",
    sa.column("id", sa.Integer()),
    sa.column("word", sa.String()),
    sa.column("level", sa.String()),
)

puzzle_words_table = sa.table(
    "puzzle_words",
    sa.column("id", sa.Integer()),
    sa.column("puzzle_id", sa.Integer()),
    sa.column("word_id", sa.Integer()),
    sa.column("answer", sa.String()),
    sa.column("clue_text", sa.Text()),
    sa.column("static_hint", sa.String()),
    sa.column("audio_url", sa.String()),
    sa.column("number", sa.Integer()),
    sa.column("direction", puzzle_direction),
    sa.column("row", sa.Integer()),
    sa.column("col", sa.Integer()),
)


def _level_value(value: Any) -> str:
    return str(getattr(value, "value", value))


def _direction_value(value: Any) -> str:
    direction = str(value or "").strip().lower()
    if direction not in {"across", "down"}:
        raise ValueError(f"Dirección inválida en grid_data: {value!r}.")
    return direction


def _grid_payload(raw: Any) -> dict[str, Any]:
    if isinstance(raw, str):
        loaded = json.loads(raw)
        return loaded if isinstance(loaded, dict) else {}
    return raw if isinstance(raw, dict) else {}


def _clue_key(number: int, direction: str) -> str:
    return f"{number}_{direction}".lower()


def _word_cells(
    row: int,
    col: int,
    direction: str,
    answer: str,
) -> set[tuple[int, int]]:
    return {
        (
            row + (index if direction == "down" else 0),
            col + (index if direction == "across" else 0),
        )
        for index in range(len(answer))
    }


def _blocked_cells(
    rows: int,
    cols: int,
    entries: list[dict[str, Any]],
) -> list[list[int]]:
    occupied: set[tuple[int, int]] = set()
    for entry in entries:
        occupied.update(
            _word_cells(
                int(entry["row"]),
                int(entry["col"]),
                str(entry["direction"]),
                str(entry["answer"]),
            )
        )
    return [
        [row, col]
        for row in range(rows)
        for col in range(cols)
        if (row, col) not in occupied
    ]


def upgrade() -> None:
    bind = op.get_bind()

    with op.batch_alter_table("puzzles") as batch_op:
        batch_op.add_column(sa.Column("rows", sa.Integer(), nullable=True))
        batch_op.add_column(sa.Column("cols", sa.Integer(), nullable=True))

    op.create_table(
        "puzzle_words",
        sa.Column("id", sa.Integer(), autoincrement=True, nullable=False),
        sa.Column("puzzle_id", sa.Integer(), nullable=False),
        sa.Column("word_id", sa.Integer(), nullable=True),
        sa.Column("answer", sa.String(length=80), nullable=False),
        sa.Column("clue_text", sa.Text(), nullable=False),
        sa.Column("static_hint", sa.String(length=120), nullable=True),
        sa.Column("audio_url", sa.String(length=255), nullable=True),
        sa.Column("number", sa.Integer(), nullable=False),
        sa.Column("direction", puzzle_direction, nullable=False),
        sa.Column("row", sa.Integer(), nullable=False),
        sa.Column("col", sa.Integer(), nullable=False),
        sa.CheckConstraint("answer <> ''", name="ck_puzzle_word_answer_not_empty"),
        sa.CheckConstraint("col >= 0", name="ck_puzzle_word_col_non_negative"),
        sa.CheckConstraint("number >= 1", name="ck_puzzle_word_number_positive"),
        sa.CheckConstraint("row >= 0", name="ck_puzzle_word_row_non_negative"),
        sa.ForeignKeyConstraint(
            ["puzzle_id"],
            ["puzzles.id"],
            ondelete="CASCADE",
        ),
        sa.ForeignKeyConstraint(
            ["word_id"],
            ["words.id"],
            ondelete="SET NULL",
        ),
        sa.PrimaryKeyConstraint("id"),
        sa.UniqueConstraint(
            "puzzle_id",
            "number",
            "direction",
            name="uq_puzzle_word_number_direction",
        ),
    )
    op.create_index(
        op.f("ix_puzzle_words_puzzle_id"),
        "puzzle_words",
        ["puzzle_id"],
        unique=False,
    )
    op.create_index(
        op.f("ix_puzzle_words_word_id"),
        "puzzle_words",
        ["word_id"],
        unique=False,
    )

    word_ids: dict[tuple[str, str], int] = {}
    for word in bind.execute(sa.select(words_table)).mappings():
        word_ids[(str(word["word"]).upper(), _level_value(word["level"]))] = int(
            word["id"]
        )

    for puzzle in bind.execute(sa.select(puzzles_table)).mappings():
        grid_data = _grid_payload(puzzle["grid_data"])
        raw_size = grid_data.get("grid_size")
        size = raw_size if isinstance(raw_size, dict) else {}
        raw_placements = grid_data.get("placements")
        placements = raw_placements if isinstance(raw_placements, list) else []
        raw_clues = grid_data.get("clues")
        clues = raw_clues if isinstance(raw_clues, list) else []
        raw_solutions = grid_data.get("solutions")
        solutions = raw_solutions if isinstance(raw_solutions, dict) else {}
        level = _level_value(puzzle["level"])

        clue_map: dict[str, dict[str, Any]] = {}
        for clue in clues:
            if not isinstance(clue, dict):
                continue
            number = clue.get("number")
            direction = clue.get("direction")
            if isinstance(number, int) and direction in {"across", "down"}:
                clue_map[_clue_key(number, direction)] = clue

        entries: list[dict[str, Any]] = []
        for placement in placements:
            if not isinstance(placement, dict):
                continue
            key = placement.get("clue_key")
            row = placement.get("row")
            col = placement.get("col")
            direction = placement.get("direction")
            if (
                not isinstance(key, str)
                or not isinstance(row, int)
                or not isinstance(col, int)
                or direction not in {"across", "down"}
            ):
                continue
            normalized_key = key.strip().lower()
            clue = clue_map.get(normalized_key, {})
            answer = solutions.get(normalized_key) or clue.get("answer")
            if not isinstance(answer, str) or not answer:
                continue
            number = clue.get("number")
            if not isinstance(number, int):
                try:
                    number = int(normalized_key.split("_", 1)[0])
                except ValueError:
                    continue
            entries.append(
                {
                    "puzzle_id": int(puzzle["id"]),
                    "word_id": word_ids.get((answer.upper(), level)),
                    "answer": answer,
                    "clue_text": str(clue.get("clue_text") or ""),
                    "static_hint": clue.get("static_hint"),
                    "audio_url": clue.get("audio_url"),
                    "number": number,
                    "direction": _direction_value(direction),
                    "row": row,
                    "col": col,
                }
            )

        rows = size.get("rows")
        cols = size.get("cols")
        if not isinstance(rows, int) or rows <= 0:
            rows = max(
                (
                    int(entry["row"])
                    + (
                        len(str(entry["answer"]))
                        if entry["direction"] == "down"
                        else 1
                    )
                    for entry in entries
                ),
                default=1,
            )
        if not isinstance(cols, int) or cols <= 0:
            cols = max(
                (
                    int(entry["col"])
                    + (
                        len(str(entry["answer"]))
                        if entry["direction"] == "across"
                        else 1
                    )
                    for entry in entries
                ),
                default=1,
            )

        bind.execute(
            puzzles_table.update()
            .where(puzzles_table.c.id == puzzle["id"])
            .values(rows=rows, cols=cols)
        )
        if entries:
            bind.execute(puzzle_words_table.insert(), entries)

    with op.batch_alter_table("puzzles") as batch_op:
        batch_op.alter_column(
            "rows",
            existing_type=sa.Integer(),
            nullable=False,
        )
        batch_op.alter_column(
            "cols",
            existing_type=sa.Integer(),
            nullable=False,
        )
        batch_op.drop_column("grid_data")


def downgrade() -> None:
    bind = op.get_bind()

    with op.batch_alter_table("puzzles") as batch_op:
        batch_op.add_column(sa.Column("grid_data", sa.JSON(), nullable=True))

    for puzzle in bind.execute(sa.select(puzzles_table)).mappings():
        entries = [
            dict(entry)
            for entry in bind.execute(
                sa.select(puzzle_words_table)
                .where(puzzle_words_table.c.puzzle_id == puzzle["id"])
                .order_by(puzzle_words_table.c.number)
            ).mappings()
        ]
        rows = int(puzzle["rows"])
        cols = int(puzzle["cols"])
        clues: list[dict[str, Any]] = []
        placements: list[dict[str, Any]] = []
        solutions: dict[str, str] = {}
        for entry in entries:
            key = _clue_key(int(entry["number"]), str(entry["direction"]))
            clues.append(
                {
                    "number": int(entry["number"]),
                    "direction": str(entry["direction"]),
                    "clue_text": str(entry["clue_text"]),
                    "static_hint": entry["static_hint"],
                    "audio_url": entry["audio_url"],
                    "length": len(str(entry["answer"])),
                }
            )
            placements.append(
                {
                    "clue_key": key,
                    "row": int(entry["row"]),
                    "col": int(entry["col"]),
                    "direction": str(entry["direction"]),
                }
            )
            solutions[key] = str(entry["answer"])

        bind.execute(
            puzzles_table.update()
            .where(puzzles_table.c.id == puzzle["id"])
            .values(
                grid_data={
                    "grid_size": {"rows": rows, "cols": cols},
                    "blocked_cells": _blocked_cells(rows, cols, entries),
                    "clues": clues,
                    "placements": placements,
                    "solutions": solutions,
                }
            )
        )

    with op.batch_alter_table("puzzles") as batch_op:
        batch_op.alter_column(
            "grid_data",
            existing_type=sa.JSON(),
            nullable=False,
        )

    op.drop_table("puzzle_words")
    with op.batch_alter_table("puzzles") as batch_op:
        batch_op.drop_column("cols")
        batch_op.drop_column("rows")

    puzzle_direction.drop(bind, checkfirst=True)
