from __future__ import annotations

import pytest

from app.services.grid_service import GridEntry, build_grid_data, puzzle_grid_data
from models import Level, Puzzle, PuzzleDirection, PuzzleWord, Word


def _entries() -> list[GridEntry]:
    return [
        GridEntry(
            answer="APPLE",
            clue_text="Fruit",
            static_hint="A red fruit",
            audio_url=None,
            number=1,
            direction="across",
            row=0,
            col=0,
        ),
        GridEntry(
            answer="PIANO",
            clue_text="Instrument",
            static_hint=None,
            audio_url=None,
            number=2,
            direction="down",
            row=0,
            col=2,
        ),
    ]


def test_build_grid_data_derives_contract_payload() -> None:
    data = build_grid_data(5, 5, _entries())

    assert data["grid_size"] == {"rows": 5, "cols": 5}
    assert len(data["blocked_cells"]) == 16
    assert [0, 0] not in data["blocked_cells"]
    assert [1, 0] in data["blocked_cells"]
    assert data["clues"] == [
        {
            "number": 1,
            "direction": "across",
            "clue_text": "Fruit",
            "static_hint": "A red fruit",
            "length": 5,
            "answer": "APPLE",
            "definition": "Fruit",
            "hint": "A red fruit",
        },
        {
            "number": 2,
            "direction": "down",
            "clue_text": "Instrument",
            "length": 5,
            "answer": "PIANO",
            "definition": "Instrument",
        },
    ]
    assert data["placements"] == [
        {"clue_key": "1_across", "row": 0, "col": 0, "direction": "across"},
        {"clue_key": "2_down", "row": 0, "col": 2, "direction": "down"},
    ]
    assert data["solutions"] == {"1_across": "APPLE", "2_down": "PIANO"}


def test_build_grid_data_rejects_out_of_bounds_word() -> None:
    entries = _entries()
    entries[1] = GridEntry(
        answer="ORBIT",
        clue_text="Orbit",
        static_hint=None,
        audio_url=None,
        number=2,
        direction="down",
        row=2,
        col=0,
    )

    with pytest.raises(ValueError, match="fuera de la grilla"):
        build_grid_data(5, 5, entries)


def test_build_grid_data_rejects_conflicting_crossing_letter() -> None:
    entries = _entries()
    entries[1] = GridEntry(
        answer="HOUSE",
        clue_text="Home",
        static_hint=None,
        audio_url=None,
        number=2,
        direction="down",
        row=0,
        col=0,
    )

    with pytest.raises(ValueError, match="Cruce incompatible"):
        build_grid_data(5, 5, entries)


def test_build_grid_data_normalizes_whitespace_and_direction() -> None:
    data = build_grid_data(
        5,
        5,
        [
            GridEntry(
                answer=" apple ",
                clue_text="Fruit",
                static_hint=None,
                audio_url=None,
                number=1,
                direction=PuzzleDirection.ACROSS,
                row=0,
                col=0,
            )
        ],
    )

    assert data["solutions"] == {"1_across": "APPLE"}
    assert data["clues"][0]["length"] == 5


def test_puzzle_grid_data_reads_orm_placements() -> None:
    puzzle = Puzzle(
        title="Frutas",
        theme="Daily life",
        level=Level.A1,
        rows=5,
        cols=5,
        puzzle_words=[
            PuzzleWord(
                answer="PIANO",
                clue_text="Instrument",
                static_hint=None,
                audio_url=None,
                number=2,
                direction=PuzzleDirection.DOWN,
                row=0,
                col=2,
            ),
            PuzzleWord(
                answer="APPLE",
                clue_text="Fruit",
                static_hint="A red fruit",
                audio_url=None,
                number=1,
                direction=PuzzleDirection.ACROSS,
                row=0,
                col=0,
            ),
        ],
    )

    data = puzzle_grid_data(puzzle)

    assert [clue["number"] for clue in data["clues"]] == [1, 2]
    assert data["solutions"] == {"1_across": "APPLE", "2_down": "PIANO"}
    assert len(data["blocked_cells"]) == 16


def test_build_grid_data_includes_synonym_hint_only_when_present() -> None:
    entries = _entries()
    entries[0] = GridEntry(
        answer="APPLE",
        clue_text="Fruit",
        static_hint="A red fruit",
        audio_url=None,
        number=1,
        direction="across",
        row=0,
        col=0,
        synonym_hint="red fruit",
    )

    data = build_grid_data(5, 5, entries)

    assert data["clues"][0]["synonym_hint"] == "red fruit"
    assert "synonym_hint" not in data["clues"][1]


def test_puzzle_grid_data_reads_linked_word_synonym_hint() -> None:
    word = Word(
        word="APPLE",
        translation="manzana",
        level=Level.A1,
        theme="Daily life",
        definition_en="A round fruit that grows on a tree.",
        synonym_hint="red fruit",
    )
    puzzle = Puzzle(
        title="Frutas",
        theme="Daily life",
        level=Level.A1,
        rows=5,
        cols=5,
        puzzle_words=[
            PuzzleWord(
                word=word,
                answer="APPLE",
                clue_text="Fruit",
                static_hint="A red fruit",
                audio_url=None,
                number=1,
                direction=PuzzleDirection.ACROSS,
                row=0,
                col=0,
            )
        ],
    )

    data = puzzle_grid_data(puzzle)

    assert data["clues"][0]["synonym_hint"] == "red fruit"
