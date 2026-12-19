from __future__ import annotations

import random
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass
from string import ascii_uppercase
from typing import Literal

from app.services.grid_service import GridEntry, build_grid_data
from models import Level, Word

Direction = Literal["across", "down"]

MIN_WORDS = 2
MAX_WORDS = 20
MIN_WORD_LENGTH = 2
MAX_WORD_LENGTH = 15
MAX_GRID_DIMENSION = 15
MAX_PLACEMENT_OFFSET = 30
MAX_ATTEMPTS = 80


class GridGenerationError(ValueError):
    """Falla amable cuando la lista no alcanza para un crucigrama."""


@dataclass(frozen=True)
class PlacedWord:
    """Palabra ubicada dentro de la grilla lógica durante el armado."""

    word: str
    row: int
    col: int
    direction: Direction


@dataclass(frozen=True)
class GeneratedEntry:
    """Pista lista para persistir como PuzzleWord."""

    word_id: int | None
    answer: str
    clue_text: str
    static_hint: str | None
    synonym_hint: str | None
    number: int
    direction: Direction
    row: int
    col: int
    example: str | None = None


@dataclass(frozen=True)
class GeneratedPuzzle:
    """Resultado completo del generador local, sin red ni IA externa."""

    rows: int
    cols: int
    level: Level
    theme: str
    entries: tuple[GeneratedEntry, ...]


def _cells(word: str, row: int, col: int, direction: Direction) -> list[tuple[int, int]]:
    return [
        (
            row + (index if direction == "down" else 0),
            col + (index if direction == "across" else 0),
        )
        for index in range(len(word))
    ]


def _grid_of(
    placed: list[PlacedWord],
) -> tuple[dict[tuple[int, int], str], dict[Direction, set[tuple[int, int]]]]:
    grid: dict[tuple[int, int], str] = {}
    direction_cells: dict[Direction, set[tuple[int, int]]] = {
        "across": set(),
        "down": set(),
    }
    for item in placed:
        for index, cell in enumerate(_cells(item.word, item.row, item.col, item.direction)):
            grid[cell] = item.word[index]
            direction_cells[item.direction].add(cell)
    return grid, direction_cells


def _candidate_starts(placed: list[PlacedWord], word: str) -> list[tuple[int, int, Direction]]:
    found: dict[tuple[int, int, Direction], None] = {}
    for item in placed:
        for placed_index, letter in enumerate(item.word):
            row = item.row + (placed_index if item.direction == "down" else 0)
            col = item.col + (placed_index if item.direction == "across" else 0)
            for word_index, new_letter in enumerate(word):
                if letter != new_letter:
                    continue
                found[(row, col - word_index, "across")] = None
                found[(row - word_index, col, "down")] = None
    return sorted(found)


def _can_place(
    grid: dict[tuple[int, int], str],
    direction_cells: dict[Direction, set[tuple[int, int]]],
    word: str,
    row: int,
    col: int,
    direction: Direction,
) -> bool:
    cells = _cells(word, row, col, direction)
    if any(
        abs(cell_row) > MAX_PLACEMENT_OFFSET or abs(cell_col) > MAX_PLACEMENT_OFFSET
        for cell_row, cell_col in cells
    ):
        return False

    crossings = 0
    for index, cell in enumerate(cells):
        existing = grid.get(cell)
        if existing is not None:
            if existing != word[index]:
                return False
            if cell in direction_cells[direction]:
                return False
            crossings += 1
            continue

        if direction == "across":
            perpendicular = ((cell[0] - 1, cell[1]), (cell[0] + 1, cell[1]))
        else:
            perpendicular = ((cell[0], cell[1] - 1), (cell[0], cell[1] + 1))
        if any(neighbor in grid for neighbor in perpendicular):
            return False

    if crossings == 0:
        return False

    first, last = cells[0], cells[-1]
    if direction == "across":
        before = (first[0], first[1] - 1)
        after = (last[0], last[1] + 1)
    else:
        before = (first[0] - 1, first[1])
        after = (last[0] + 1, last[1])
    return before not in grid and after not in grid


def _bounding_area(placed: list[PlacedWord]) -> int:
    cells = [
        cell
        for item in placed
        for cell in _cells(item.word, item.row, item.col, item.direction)
    ]
    rows = [cell[0] for cell in cells]
    cols = [cell[1] for cell in cells]
    return (max(rows) - min(rows) + 1) * (max(cols) - min(cols) + 1)


def _try_layout(words: list[str], rng: random.Random) -> list[PlacedWord] | None:
    pool = list(dict.fromkeys(words))
    rng.shuffle(pool)
    pool.sort(key=lambda item: (-len(item), item))

    placed = [PlacedWord(pool[0], 0, 0, "across")]
    for word in pool[1:]:
        grid, direction_cells = _grid_of(placed)
        options = [
            (row, col, direction)
            for row, col, direction in _candidate_starts(placed, word)
            if _can_place(grid, direction_cells, word, row, col, direction)
        ]
        if not options:
            return None
        rng.shuffle(options)
        options.sort(
            key=lambda option: _bounding_area(
                [*placed, PlacedWord(word, option[0], option[1], option[2])]
            )
        )
        row, col, direction = options[0]
        placed.append(PlacedWord(word, row, col, direction))

    return placed


def _normalize(placed: list[PlacedWord]) -> tuple[list[PlacedWord], int, int]:
    cells = [
        cell
        for item in placed
        for cell in _cells(item.word, item.row, item.col, item.direction)
    ]
    min_row = min(cell[0] for cell in cells)
    min_col = min(cell[1] for cell in cells)
    max_row = max(cell[0] for cell in cells)
    max_col = max(cell[1] for cell in cells)

    normalized = [
        PlacedWord(
            item.word,
            item.row - min_row,
            item.col - min_col,
            item.direction,
        )
        for item in placed
    ]
    return normalized, max_row - min_row + 1, max_col - min_col + 1


def _numbered_entries(placed: list[PlacedWord]) -> list[tuple[int, PlacedWord]]:
    starts = sorted({(item.row, item.col) for item in placed})
    number_for = {start: index + 1 for index, start in enumerate(starts)}
    ordered = sorted(placed, key=lambda item: (item.row, item.col, item.direction))
    return [(number_for[(item.row, item.col)], item) for item in ordered]


def _layout_seed(words: Sequence[str]) -> int:
    seed = 17
    for character in "|".join(sorted(words)):
        seed = (seed * 31 + ord(character)) % 2_147_483_647
    return seed


def _find_layout(words: list[str]) -> list[PlacedWord] | None:
    rng = random.Random(_layout_seed(words))
    for _ in range(MAX_ATTEMPTS):
        placed = _try_layout(words, rng)
        if placed is not None and len(placed) == len(set(words)):
            return placed
    return None


def _dominant(values: list[str], fallback: str) -> str:
    cleaned = [value.strip() for value in values if value and value.strip()]
    if not cleaned:
        return fallback
    return Counter(cleaned).most_common(1)[0][0]


def _usable_words(words: Sequence[Word]) -> list[tuple[str, Word]]:
    usable: list[tuple[str, Word]] = []
    seen: set[str] = set()
    for word in words:
        answer = (word.word or "").strip().upper()
        if not MIN_WORD_LENGTH <= len(answer) <= MAX_WORD_LENGTH:
            continue
        if any(character not in ascii_uppercase for character in answer):
            continue
        if answer in seen:
            continue
        seen.add(answer)
        usable.append((answer, word))
    return usable


def generate_puzzle(
    words: Sequence[Word],
    *,
    max_dimension: int = MAX_GRID_DIMENSION,
) -> GeneratedPuzzle:
    """Arma un crucigrama conectado usando solo el banco léxico local."""
    if len(words) < MIN_WORDS:
        raise GridGenerationError(
            "Para generar un crucigrama necesitamos al menos dos palabras."
        )

    usable = _usable_words(words)
    if len(usable) < MIN_WORDS:
        raise GridGenerationError(
            "Necesitamos al menos dos palabras de 2 a 15 letras, "
            "sin espacios ni acentos, para armar el crucigrama."
        )
    if len(usable) > MAX_WORDS:
        raise GridGenerationError(
            "La lista tiene más de 20 palabras jugables. "
            "Probá con una lista más breve para generar un crucigrama cómodo."
        )

    answers = [answer for answer, _ in usable]
    placed = _find_layout(answers)
    if placed is None:
        raise GridGenerationError(
            "No pudimos cruzar todas las palabras. "
            "Probá con palabras que compartan alguna letra."
        )

    normalized, rows, cols = _normalize(placed)
    if rows > max_dimension or cols > max_dimension:
        raise GridGenerationError(
            "La grilla sería demasiado grande. "
            "Probá con palabras más cortas o con una lista más breve."
        )

    lookup = {answer: word for answer, word in usable}
    entries: list[GeneratedEntry] = []
    grid_entries: list[GridEntry] = []
    for number, item in _numbered_entries(normalized):
        source = lookup[item.word]
        synonym_hint = (source.synonym_hint or "").strip() or None
        example = (source.example or "").strip() or None
        static_hint = synonym_hint
        entries.append(
            GeneratedEntry(
                word_id=source.id,
                answer=item.word,
                clue_text=source.definition_en,
                static_hint=static_hint,
                synonym_hint=synonym_hint,
                number=number,
                direction=item.direction,
                row=item.row,
                col=item.col,
                example=example,
            )
        )
        grid_entries.append(
            GridEntry(
                answer=item.word,
                clue_text=source.definition_en,
                static_hint=static_hint,
                audio_url=None,
                number=number,
                direction=item.direction,
                row=item.row,
                col=item.col,
                synonym_hint=synonym_hint,
                example=example,
            )
        )

    build_grid_data(rows, cols, grid_entries)

    levels = [getattr(word.level, "value", str(word.level)) for _, word in usable]
    level_value = _dominant(levels, "A1")
    level = Level(level_value) if level_value in {member.value for member in Level} else Level.A1
    theme = _dominant([word.theme for _, word in usable], "Custom")

    return GeneratedPuzzle(
        rows=rows,
        cols=cols,
        level=level,
        theme=theme,
        entries=tuple(entries),
    )
