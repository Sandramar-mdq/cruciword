from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from string import ascii_uppercase

from models import Puzzle


@dataclass(frozen=True)
class GridEntry:
    answer: str
    clue_text: str
    static_hint: str | None
    audio_url: str | None
    number: int
    direction: str
    row: int
    col: int
    synonym_hint: str | None = None


def _direction_value(value: object) -> str:
    direction = str(getattr(value, "value", value)).strip().lower()
    if direction not in {"across", "down"}:
        raise ValueError(f"Dirección inválida: {value!r}.")
    return direction


def _clue_key(number: int, direction: str) -> str:
    return f"{number}_{direction}".lower()


def _answer(entry: GridEntry) -> str:
    return entry.answer.strip().upper()


def _word_cells(entry: GridEntry) -> set[tuple[int, int]]:
    answer = _answer(entry)
    direction = _direction_value(entry.direction)
    return {
        (
            entry.row + (index if direction == "down" else 0),
            entry.col + (index if direction == "across" else 0),
        )
        for index in range(len(answer))
    }


def validate_grid_data(
    rows: int,
    cols: int,
    entries: Sequence[GridEntry],
) -> None:
    if rows <= 0 or cols <= 0:
        raise ValueError("grid_size inválido.")
    if not entries:
        raise ValueError("Faltan pistas.")

    occupied: dict[tuple[int, int], str] = {}
    keys: set[str] = set()

    for entry in entries:
        direction = _direction_value(entry.direction)
        answer = _answer(entry)
        if not answer or any(character not in ascii_uppercase for character in answer):
            raise ValueError(f"Respuesta no alfabética: {entry.number}_{direction}.")
        if entry.number < 1:
            raise ValueError("Número de pista inválido.")

        key = _clue_key(entry.number, direction)
        if key in keys:
            raise ValueError(f"Pista duplicada: {key}.")
        keys.add(key)

        for index, letter in enumerate(answer):
            target_row = entry.row + (index if direction == "down" else 0)
            target_col = entry.col + (index if direction == "across" else 0)
            if not (0 <= target_row < rows and 0 <= target_col < cols):
                raise ValueError(f"Palabra fuera de la grilla: {key}.")
            existing = occupied.get((target_row, target_col))
            if existing is not None and existing != letter:
                raise ValueError(
                    f"Cruce incompatible: {key} en ({target_row}, {target_col})."
                )
            occupied[(target_row, target_col)] = letter


def blocked_cells(
    rows: int,
    cols: int,
    entries: Sequence[GridEntry],
) -> list[list[int]]:
    occupied: set[tuple[int, int]] = set()
    for entry in entries:
        occupied.update(_word_cells(entry))
    return [
        [row, col]
        for row in range(rows)
        for col in range(cols)
        if (row, col) not in occupied
    ]


def build_grid_data(
    rows: int,
    cols: int,
    entries: Sequence[GridEntry],
) -> dict[str, object]:
    ordered = sorted(entries, key=lambda entry: entry.number)
    validate_grid_data(rows, cols, ordered)

    clues: list[dict[str, object]] = []
    placements: list[dict[str, object]] = []
    solutions: dict[str, str] = {}

    for entry in ordered:
        direction = _direction_value(entry.direction)
        key = _clue_key(entry.number, direction)
        answer = _answer(entry)
        clue: dict[str, object] = {
            "number": entry.number,
            "direction": direction,
            "clue_text": entry.clue_text,
            "static_hint": entry.static_hint,
            "audio_url": entry.audio_url,
            "length": len(answer),
        }
        if entry.synonym_hint:
            clue["synonym_hint"] = entry.synonym_hint
        clues.append(clue)
        placements.append(
            {
                "clue_key": key,
                "row": entry.row,
                "col": entry.col,
                "direction": direction,
            }
        )
        solutions[key] = answer

    return {
        "grid_size": {"rows": rows, "cols": cols},
        "blocked_cells": blocked_cells(rows, cols, ordered),
        "clues": clues,
        "placements": placements,
        "solutions": solutions,
    }


def puzzle_grid_data(puzzle: Puzzle) -> dict[str, object]:
    entries = [
        GridEntry(
            answer=word.answer,
            clue_text=word.clue_text,
            static_hint=word.static_hint,
            audio_url=word.audio_url,
            number=word.number,
            direction=_direction_value(word.direction),
            row=word.row,
            col=word.col,
            synonym_hint=word.word.synonym_hint if word.word else None,
        )
        for word in sorted(puzzle.puzzle_words, key=lambda item: item.number)
    ]
    return build_grid_data(puzzle.rows, puzzle.cols, entries)
