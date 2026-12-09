from __future__ import annotations

import argparse
import json
import random
import sys
from dataclasses import dataclass
from pathlib import Path
from string import ascii_uppercase
from typing import Literal

PROJECT_ROOT = Path(__file__).resolve().parents[1]
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from app.data.pack_corpus import (
    A1_PACK_1,
    CorpusBlock,
    CorpusPack,
    CorpusWord,
)
from app.services.grid_service import (
    GridEntry,
    build_grid_data,
    validate_grid_data,
)
from models import Level

Direction = Literal["across", "down"]

PADDING = 1
MIN_WORDS = 3
MAX_WORDS = 4
MIN_WORD_LENGTH = 2
MAX_WORD_LENGTH = 5
MAX_GRID_DIMENSION = 10
MAX_PLACEMENT_OFFSET = 12
EXPECTED_BLOCKS = 4
MINIS_PER_BLOCK = 6
DEFAULT_SEED = 2026
MAX_ATTEMPTS_PER_BLOCK = 20000


@dataclass(frozen=True)
class PlacedWord:
    """Palabra ya colocada dentro de una grilla logica."""

    word: str
    row: int
    col: int
    direction: Direction


def _cells(word: str, row: int, col: int, direction: str) -> list[tuple[int, int]]:
    return [
        (
            row + (index if direction == "down" else 0),
            col + (index if direction == "across" else 0),
        )
        for index in range(len(word))
    ]


def _grid_of(placed: list[PlacedWord]) -> tuple[dict[tuple[int, int], str], dict[str, set[tuple[int, int]]]]:
    grid: dict[tuple[int, int], str] = {}
    direction_cells: dict[str, set[tuple[int, int]]] = {"across": set(), "down": set()}
    for item in placed:
        for index, cell in enumerate(_cells(item.word, item.row, item.col, item.direction)):
            grid[cell] = item.word[index]
            direction_cells[item.direction].add(cell)
    return grid, direction_cells


def _candidate_starts(placed: list[PlacedWord], word: str) -> list[tuple[int, int, str]]:
    found: dict[tuple[int, int, str], None] = {}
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
    direction_cells: dict[str, set[tuple[int, int]]],
    word: str,
    row: int,
    col: int,
    direction: str,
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
    pool.sort(key=lambda item: -len(item))

    placed = [PlacedWord(pool[0], 0, 0, "across")]
    for word in pool[1:]:
        grid, direction_cells = _grid_of(placed)
        options = [
            (row, col, direction)
            for row, col, direction in _candidate_starts(placed, word)
            if _can_place(grid, direction_cells, word, row, col, direction)
        ]
        if not options:
            continue
        rng.shuffle(options)
        options.sort(
            key=lambda option: _bounding_area(
                [*placed, PlacedWord(word, option[0], option[1], option[2])]
            )
        )
        row, col, direction = options[0]
        placed.append(PlacedWord(word, row, col, direction))

    return placed if len(placed) >= MIN_WORDS else None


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
            item.row - min_row + PADDING,
            item.col - min_col + PADDING,
            item.direction,
        )
        for item in placed
    ]
    rows = (max_row - min_row + 1) + 2 * PADDING
    cols = (max_col - min_col + 1) + 2 * PADDING
    return normalized, rows, cols


def _numbered_entries(placed: list[PlacedWord]) -> list[tuple[int, PlacedWord]]:
    starts = sorted({(item.row, item.col) for item in placed})
    number_for = {start: index + 1 for index, start in enumerate(starts)}
    ordered = sorted(placed, key=lambda item: (item.row, item.col, item.direction))
    return [(number_for[(item.row, item.col)], item) for item in ordered]


def _build_mini(
    *,
    mini_id: str,
    title: str,
    level: str,
    theme: str,
    block: CorpusBlock,
    placed: list[PlacedWord],
    rows: int,
    cols: int,
) -> dict[str, object]:
    word_lookup = {item.word.strip().upper(): item for item in block.words}
    grid_entries: list[GridEntry] = []
    rich_entries: list[dict[str, object]] = []

    for number, item in _numbered_entries(placed):
        source = word_lookup[item.word]
        static_hint = source.static_hint or source.clue_en
        synonym_hint = (source.synonym_hint or "").strip()
        if synonym_hint.casefold() == source.clue_en.strip().casefold():
            synonym_hint = ""
        if static_hint.strip().casefold() == source.clue_en.strip().casefold():
            static_hint = synonym_hint or static_hint
        grid_entries.append(
            GridEntry(
                answer=item.word,
                clue_text=source.clue_en,
                static_hint=static_hint,
                synonym_hint=synonym_hint or None,
                audio_url=None,
                number=number,
                direction=item.direction,
                row=item.row,
                col=item.col,
            )
        )
        rich_entries.append(
            {
                "number": number,
                "direction": item.direction,
                "orientation": "horizontal" if item.direction == "across" else "vertical",
                "row": item.row,
                "col": item.col,
                "length": len(item.word),
                "answer": item.word,
                "clue": source.clue_en,
                "example": source.example,
                "source": source.source,
                "static_hint": static_hint,
                "synonym_hint": synonym_hint,
            }
        )

    grid_data = build_grid_data(rows, cols, grid_entries)
    return {
        "mini_id": mini_id,
        "title": title,
        "level": level,
        "theme": theme,
        "grid_size": grid_data["grid_size"],
        "blocked_cells": grid_data["blocked_cells"],
        "entries": rich_entries,
        "clues": grid_data["clues"],
        "placements": grid_data["placements"],
        "solutions": grid_data["solutions"],
    }


def _generate_block(
    block: CorpusBlock,
    *,
    level: str,
    minis_per_block: int,
    seed: int,
) -> list[dict[str, object]]:
    rng = random.Random(seed)
    words = [item.word.strip().upper() for item in block.words]
    seen_layouts: set[frozenset[str]] = set()
    minis: list[dict[str, object]] = []
    attempts = 0

    while len(minis) < minis_per_block and attempts < MAX_ATTEMPTS_PER_BLOCK:
        attempts += 1
        sample_size = rng.choice([MIN_WORDS, MAX_WORDS, MAX_WORDS])
        sample = rng.sample(words, sample_size)
        layout = _try_layout(sample, rng)
        if layout is None:
            continue

        layout, rows, cols = _normalize(layout)
        if rows > MAX_GRID_DIMENSION or cols > MAX_GRID_DIMENSION:
            continue

        signature = frozenset(item.word for item in layout)
        if len(signature) < MIN_WORDS or signature in seen_layouts:
            continue

        seen_layouts.add(signature)
        index = len(minis) + 1
        minis.append(
            _build_mini(
                mini_id=f"{block.block_id}-M{index:02d}",
                title=f"{block.title} {index}",
                level=level,
                theme=block.theme,
                block=block,
                placed=layout,
                rows=rows,
                cols=cols,
            )
        )

    if len(minis) != minis_per_block:
        raise RuntimeError(
            f"No se pudieron generar {minis_per_block} minicrucigramas limpios "
            f"para el bloque {block.block_id!r} tras {attempts} intentos."
        )
    return minis


def build_pack(
    corpus: CorpusPack,
    *,
    seed: int = DEFAULT_SEED,
    minis_per_block: int = MINIS_PER_BLOCK,
) -> dict[str, object]:
    """Genera un pack completo con bloques y minicrucigramas validados."""
    _validate_corpus(corpus)
    level = getattr(corpus.level, "value", corpus.level)
    blocks: list[dict[str, object]] = []

    for block in corpus.blocks:
        minis = _generate_block(
            block,
            level=level,
            minis_per_block=minis_per_block,
            seed=seed + block.order * 1000,
        )
        blocks.append(
            {
                "block_id": block.block_id,
                "title": block.title,
                "theme": block.theme,
                "order": block.order,
                "description": block.description,
                "level": level,
                "minis": minis,
            }
        )

    pack: dict[str, object] = {
        "pack_id": corpus.pack_id,
        "level": level,
        "title": corpus.title,
        "version": corpus.version,
        "seed": seed,
        "blocks": blocks,
    }
    validate_pack(pack, minis_per_block=minis_per_block)
    return pack


def _validate_corpus(corpus: CorpusPack) -> None:
    if len(corpus.blocks) != EXPECTED_BLOCKS:
        raise ValueError(
            f"El pack {corpus.pack_id!r} debe tener {EXPECTED_BLOCKS} bloques."
        )
    for block in corpus.blocks:
        if len(block.words) < MAX_WORDS:
            raise ValueError(
                f"El bloque {block.block_id!r} necesita al menos {MAX_WORDS} palabras."
            )
        seen: set[str] = set()
        for item in block.words:
            word = item.word.strip().upper()
            if not MIN_WORD_LENGTH <= len(word) <= MAX_WORD_LENGTH:
                raise ValueError(
                    f"La palabra {item.word!r} debe tener entre "
                    f"{MIN_WORD_LENGTH} y {MAX_WORD_LENGTH} letras."
                )
            if any(character not in ascii_uppercase for character in word):
                raise ValueError(f"La palabra {item.word!r} debe contener solo A-Z.")
            if not item.clue_en.strip() or not item.source.strip():
                raise ValueError(f"La palabra {item.word!r} requiere pista y fuente.")
            if word in seen:
                raise ValueError(f"Palabra duplicada en {block.block_id!r}: {word}.")
            seen.add(word)


def _validate_clean_adjacency(entries: list[GridEntry]) -> None:
    word_cells = [
        set(_cells(entry.answer.upper(), entry.row, entry.col, entry.direction))
        for entry in entries
    ]
    for cells in word_cells:
        for row, col in cells:
            for neighbor in ((row + 1, col), (row, col + 1)):
                if not any(neighbor in other for other in word_cells):
                    continue
                if not any((row, col) in other and neighbor in other for other in word_cells):
                    raise ValueError(
                        f"Adyacencia invalida entre celdas ({row}, {col}) y {neighbor}."
                    )


def _validate_connected(entries: list[GridEntry]) -> None:
    word_cells = [
        set(_cells(entry.answer.upper(), entry.row, entry.col, entry.direction))
        for entry in entries
    ]
    connected = {0}
    pending = [0]
    while pending:
        current = pending.pop()
        for index, cells in enumerate(word_cells):
            if index not in connected and word_cells[current] & cells:
                connected.add(index)
                pending.append(index)
    if len(connected) != len(word_cells):
        raise ValueError("El minicrucigrama contiene palabras desconectadas.")


def validate_pack(pack: dict[str, object], *, minis_per_block: int = MINIS_PER_BLOCK) -> None:
    """Valida la estructura completa y las grillas generadas del pack."""
    raw_blocks = pack.get("blocks")
    if not isinstance(raw_blocks, list) or len(raw_blocks) != EXPECTED_BLOCKS:
        raise ValueError(f"El pack debe contener {EXPECTED_BLOCKS} bloques.")

    for block in raw_blocks:
        if not isinstance(block, dict):
            raise TypeError("Bloque invalido.")
        raw_minis = block.get("minis")
        if not isinstance(raw_minis, list) or len(raw_minis) != minis_per_block:
            raise ValueError(
                f"El bloque {block.get('block_id')!r} debe contener "
                f"{minis_per_block} minicrucigramas."
            )

        signatures: set[frozenset[str]] = set()
        for mini in raw_minis:
            if not isinstance(mini, dict):
                raise TypeError("Minicrucigrama invalido.")
            raw_entries = mini.get("entries")
            raw_size = mini.get("grid_size")
            if not isinstance(raw_entries, list) or not isinstance(raw_size, dict):
                raise TypeError("Minicrucigrama incompleto.")
            if not MIN_WORDS <= len(raw_entries) <= MAX_WORDS:
                raise ValueError(
                    f"El minicrucigrama {mini.get('mini_id')!r} debe tener "
                    f"entre {MIN_WORDS} y {MAX_WORDS} palabras."
                )

            rows = raw_size.get("rows")
            cols = raw_size.get("cols")
            if not isinstance(rows, int) or not isinstance(cols, int):
                raise TypeError("grid_size invalido.")
            if rows > MAX_GRID_DIMENSION or cols > MAX_GRID_DIMENSION:
                raise ValueError("grid_size excede el maximo permitido.")

            entries: list[GridEntry] = []
            answers: set[str] = set()
            keys: set[str] = set()
            for raw_entry in raw_entries:
                if not isinstance(raw_entry, dict):
                    raise TypeError("Entrada invalida.")
                answer = str(raw_entry.get("answer", "")).strip().upper()
                clue = raw_entry.get("clue")
                source = raw_entry.get("source")
                direction = raw_entry.get("direction")
                number = raw_entry.get("number")
                row = raw_entry.get("row")
                col = raw_entry.get("col")
                length = raw_entry.get("length")

                if not MIN_WORD_LENGTH <= len(answer) <= MAX_WORD_LENGTH:
                    raise ValueError(f"Respuesta fuera de rango: {answer!r}.")
                if any(character not in ascii_uppercase for character in answer):
                    raise ValueError(f"Respuesta no alfabetica: {answer!r}.")
                if not isinstance(clue, str) or not clue.strip():
                    raise ValueError(f"Pista vacia para {answer!r}.")
                if not isinstance(source, str) or not source.strip():
                    raise ValueError(f"Fuente vacia para {answer!r}.")
                if direction not in {"across", "down"}:
                    raise ValueError(f"Direccion invalida para {answer!r}.")
                if not isinstance(number, int) or number < 1:
                    raise ValueError(f"Numero invalido para {answer!r}.")
                if not isinstance(row, int) or not isinstance(col, int):
                    raise TypeError(f"Coordenadas invalidas para {answer!r}.")
                if not isinstance(length, int) or length != len(answer):
                    raise ValueError(f"Longitud inconsistente para {answer!r}.")
                if answer in answers:
                    raise ValueError(f"Respuesta duplicada en minicrucigrama: {answer}.")

                key = f"{number}_{direction}"
                if key in keys:
                    raise ValueError(f"Pista duplicada: {key}.")
                keys.add(key)
                answers.add(answer)
                entries.append(
                    GridEntry(
                        answer=answer,
                        clue_text=clue,
                        static_hint=raw_entry.get("static_hint"),
                        audio_url=None,
                        number=number,
                        direction=direction,
                        row=row,
                        col=col,
                    )
                )

            signature = frozenset(answers)
            if signature in signatures:
                raise ValueError(
                    f"Minicrucigramas repetidos en el bloque {block.get('block_id')!r}."
                )
            signatures.add(signature)

            validate_grid_data(rows, cols, entries)
            _validate_clean_adjacency(entries)
            _validate_connected(entries)


def _slug(text: str) -> str:
    cleaned = "".join(character.lower() if character.isalnum() else "_" for character in text)
    return "_".join(part for part in cleaned.split("_") if part)


def _write_json(path: Path, payload: object) -> None:
    path.write_text(
        json.dumps(payload, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )


def export_pack(pack: dict[str, object], output_root: str | Path) -> Path:
    """Exporta el pack como manifiesto y un archivo JSON por bloque."""
    root = Path(output_root)
    level = str(pack["level"])
    code = str(pack["pack_id"]).split("-")[-1]
    pack_folder = root / level / f"pack_{code[1:].zfill(2)}"
    pack_folder.mkdir(parents=True, exist_ok=True)

    block_summaries: list[dict[str, object]] = []
    raw_blocks = pack["blocks"]
    assert isinstance(raw_blocks, list)
    for block in raw_blocks:
        assert isinstance(block, dict)
        order = int(block["order"])
        file_name = f"block_{order:02d}_{_slug(str(block['title']))}.json"
        block_payload = {
            "block_id": block["block_id"],
            "title": block["title"],
            "theme": block["theme"],
            "order": block["order"],
            "description": block["description"],
            "level": block["level"],
            "minis": block["minis"],
        }
        _write_json(pack_folder / file_name, block_payload)
        block_summaries.append(
            {
                "block_id": block["block_id"],
                "title": block["title"],
                "theme": block["theme"],
                "order": block["order"],
                "description": block["description"],
                "file": file_name,
                "mini_count": len(block["minis"]),
            }
        )

    summary = {
        key: pack[key]
        for key in ("pack_id", "level", "title", "version", "seed")
    }
    summary["blocks"] = block_summaries
    _write_json(pack_folder / "pack.json", summary)
    return pack_folder


def load_corpus_from_json(path: str | Path) -> CorpusPack:
    """Carga un corpus alternativo desde JSON con la estructura esperada."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    level = Level(str(raw.get("level", Level.A1.value)))
    blocks: list[CorpusBlock] = []
    for raw_block in raw["blocks"]:
        words = tuple(
            CorpusWord(
                word=item["word"],
                clue_en=item["clue"],
                example=item.get("example", ""),
                source=item.get("source", "teacher-authored"),
                static_hint=item.get("static_hint") or item["clue"],
                level=level,
            )
            for item in raw_block["words"]
        )
        blocks.append(
            CorpusBlock(
                block_id=raw_block["block_id"],
                title=raw_block["title"],
                theme=raw_block["theme"],
                order=int(raw_block["order"]),
                description=raw_block.get("description", ""),
                words=words,
            )
        )
    return CorpusPack(
        pack_id=raw["pack_id"],
        level=level,
        title=raw["title"],
        version=int(raw.get("version", 1)),
        blocks=tuple(blocks),
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(
        description="Genera packs modulares de minicrucigramas para CruciWord.",
    )
    parser.add_argument(
        "--corpus",
        type=Path,
        default=None,
        help="Ruta a un corpus JSON alternativo; por defecto usa el Pack A1.",
    )
    parser.add_argument(
        "--output",
        type=Path,
        default=PROJECT_ROOT / "app" / "data" / "packs",
        help="Directorio raiz donde se escriben los packs.",
    )
    parser.add_argument(
        "--seed",
        type=int,
        default=DEFAULT_SEED,
        help="Semilla reproducible del generador.",
    )
    args = parser.parse_args(argv)

    corpus = load_corpus_from_json(args.corpus) if args.corpus else A1_PACK_1
    pack = build_pack(corpus, seed=args.seed)
    pack_folder = export_pack(pack, args.output)
    total_minis = sum(len(block["minis"]) for block in pack["blocks"])  # type: ignore[index]
    print(
        f"Pack {pack['pack_id']} generado en {pack_folder}: "
        f"{len(pack['blocks'])} bloques, {total_minis} minicrucigramas."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
