from __future__ import annotations

import pytest

from app.data.grids import GRID_SPECS, GridSpec, build_grid_data, validate_grid_data
from models import Level


@pytest.mark.parametrize("spec", GRID_SPECS)
def test_grid_spec_is_mathematically_coherent(spec: GridSpec) -> None:
    data = build_grid_data(spec)
    size = data["grid_size"]
    placements = data["placements"]
    solutions = data["solutions"]
    clues = data["clues"]

    assert isinstance(size, dict)
    assert isinstance(placements, list)
    assert isinstance(solutions, dict)
    assert isinstance(clues, list)
    assert len(placements) == len(solutions) == len(clues)

    occupied: dict[tuple[int, int], str] = {}
    for placement in placements:
        key = placement["clue_key"]
        answer = solutions[key]
        for index, letter in enumerate(answer):
            row = placement["row"] + (index if placement["direction"] == "down" else 0)
            col = placement["col"] + (index if placement["direction"] == "across" else 0)
            assert 0 <= row < size["rows"]
            assert 0 <= col < size["cols"]
            assert occupied.setdefault((row, col), letter) == letter

    expected_blocked = [
        [row, col]
        for row in range(size["rows"])
        for col in range(size["cols"])
        if (row, col) not in occupied
    ]
    assert data["blocked_cells"] == expected_blocked

    for clue in clues:
        key = f"{clue['number']}_{clue['direction']}".lower()
        assert clue["length"] == len(solutions[key])
        assert clue["static_hint"]

    validate_grid_data(data)


def test_grid_specs_cover_all_cefr_levels() -> None:
    levels = [spec.level for spec in GRID_SPECS]
    assert set(levels) == set(Level)
    assert all(levels.count(level) >= 1 for level in Level)
    assert levels.count(Level.B1) >= 3
    assert levels.count(Level.B2) >= 3
    assert levels.count(Level.C1) >= 3


def test_grid_spec_examples_are_not_empty() -> None:
    assert all(word.example.strip() for spec in GRID_SPECS for word in spec.words)


def _spec(title: str, level: Level) -> GridSpec:
    matches = [spec for spec in GRID_SPECS if spec.title == title and spec.level == level]
    assert len(matches) == 1
    return matches[0]


def test_a1_grid_has_five_clean_connected_words() -> None:
    data = build_grid_data(_spec("Primeras palabras", Level.A1))
    placements = data["placements"]
    solutions = data["solutions"]

    assert solutions == {
        "1_down": "CUP",
        "2_down": "BREAD",
        "3_down": "CAT",
        "4_across": "APPLE",
        "5_across": "HAND",
    }
    assert sorted(len(answer) for answer in solutions.values()) == [3, 3, 4, 5, 5]

    word_cells: dict[str, set[tuple[int, int]]] = {}
    for placement in placements:
        key = placement["clue_key"]
        answer = solutions[key]
        word_cells[key] = {
            (
                placement["row"] + (index if placement["direction"] == "down" else 0),
                placement["col"] + (index if placement["direction"] == "across" else 0),
            )
            for index in range(len(answer))
        }

    occupied = set().union(*word_cells.values())
    assert len(occupied) == 16
    for row, col in occupied:
        for row_offset, col_offset in ((1, 0), (-1, 0), (0, 1), (0, -1)):
            neighbor = (row + row_offset, col + col_offset)
            if neighbor in occupied:
                assert any(
                    (row, col) in cells and neighbor in cells
                    for cells in word_cells.values()
                )

    connected = {next(iter(word_cells))}
    pending = list(connected)
    while pending:
        key = pending.pop()
        for other, cells in word_cells.items():
            if other not in connected and word_cells[key] & cells:
                connected.add(other)
                pending.append(other)
    assert connected == set(word_cells)


def test_validator_rejects_incompatible_crossings() -> None:
    data = build_grid_data(GRID_SPECS[0])
    data["solutions"]["4_across"] = "APPLX"

    with pytest.raises(ValueError, match="Cruce incompatible"):
        validate_grid_data(data)


def test_validator_rejects_words_outside_the_grid() -> None:
    data = build_grid_data(GRID_SPECS[0])
    data["placements"][0]["col"] = 99

    with pytest.raises(ValueError, match="fuera de la grilla"):
        validate_grid_data(data)
