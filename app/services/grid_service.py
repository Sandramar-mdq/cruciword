from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from string import ascii_uppercase
from typing import Any

from models import Puzzle


def _compact_dict(data: dict[str, Any]) -> dict[str, Any]:
    return {key: value for key, value in data.items() if value not in (None, "", [], {})}


def _normalize_text(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = " ".join(str(value).strip().split())
    return cleaned or None


def _entry_origin(puzzle: Puzzle, word: Any) -> dict[str, Any]:
    scope = "classroom" if puzzle.classroom_id is not None else "global"
    classroom = getattr(puzzle, "classroom", None)
    owner_id = getattr(classroom, "teacher_id", None)
    if owner_id is None and word is not None:
        # Sin relación directa puzzle->word_list: inferimos dueño por listas del aula.
        owner_id = None
    return _compact_dict(
        {
            "scope": scope,
            "owner_id": owner_id,
            "classroom_id": puzzle.classroom_id,
        }
    )


def _entry_lineage(puzzle: Puzzle, puzzle_word: Any) -> dict[str, Any]:
    return _compact_dict(
        {
            "word_id": getattr(puzzle_word, "word_id", None),
            "puzzle_id": puzzle.id,
            "puzzle_word_id": getattr(puzzle_word, "id", None),
            "list_id": None,
        }
    )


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
    example: str | None = None
    origin: dict[str, Any] | None = None
    lineage: dict[str, Any] | None = None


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
        definition = _normalize_text(entry.clue_text) or ""
        hint = _normalize_text(entry.synonym_hint) or _normalize_text(entry.static_hint)
        example = _normalize_text(entry.example)
        clue: dict[str, object] = {
            "number": entry.number,
            "direction": direction,
            # Campos legados (compat): se mantienen, pero el contrato canónico es definition/hint.
            "clue_text": definition,
            "static_hint": _normalize_text(entry.static_hint),
            "audio_url": entry.audio_url,
            "length": len(answer),
            # Contrato unificado.
            "answer": answer,
            "definition": definition,
            "hint": hint,
            "example": example,
            "origin": entry.origin or {},
            "lineage": entry.lineage or {},
        }
        if entry.synonym_hint:
            clue["synonym_hint"] = _normalize_text(entry.synonym_hint)
        if example:
            clue["example"] = example
        clues.append(_compact_dict(clue))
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
            answer=pw.answer,
            clue_text=pw.clue_text,
            static_hint=pw.static_hint,
            audio_url=pw.audio_url,
            number=pw.number,
            direction=_direction_value(pw.direction),
            row=pw.row,
            col=pw.col,
            # Snapshot vivo de Word solo como respaldo de campos no persistidos en PuzzleWord.
            synonym_hint=getattr(pw.word, "synonym_hint", None) if pw.word else None,
            example=getattr(pw.word, "example", None) if pw.word else None,
            origin=_entry_origin(puzzle, pw.word),
            lineage=_entry_lineage(puzzle, pw),
        )
        for pw in sorted(puzzle.puzzle_words, key=lambda item: item.number)
    ]
    return build_grid_data(puzzle.rows, puzzle.cols, entries)
