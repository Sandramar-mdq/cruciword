from __future__ import annotations

import copy
import json
from pathlib import Path

import pytest

from app.services.grid_service import GridEntry, validate_grid_data
from scripts.build_pack import A1_PACK_1, build_pack, export_pack, validate_pack

COMMITTED_PACK_DIR = (
    Path(__file__).resolve().parents[1] / "app" / "data" / "packs" / "A1" / "pack_01"
)


@pytest.fixture(scope="module")
def pack() -> dict[str, object]:
    return build_pack(A1_PACK_1, seed=2026)


def _entries(mini: dict[str, object]) -> list[GridEntry]:
    raw_entries = mini["entries"]
    assert isinstance(raw_entries, list)
    return [
        GridEntry(
            answer=str(item["answer"]),
            clue_text=str(item["clue"]),
            static_hint=item.get("static_hint"),
            audio_url=None,
            number=int(item["number"]),
            direction=str(item["direction"]),
            row=int(item["row"]),
            col=int(item["col"]),
        )
        for item in raw_entries
    ]


def _cells_ordered(entry: GridEntry) -> list[tuple[int, int]]:
    return [
        (
            entry.row + (index if entry.direction == "down" else 0),
            entry.col + (index if entry.direction == "across" else 0),
        )
        for index in range(len(entry.answer))
    ]


def _cells(entry: GridEntry) -> set[tuple[int, int]]:
    return set(_cells_ordered(entry))


def _minis(pack_data: dict[str, object]) -> list[dict[str, object]]:
    raw_blocks = pack_data["blocks"]
    assert isinstance(raw_blocks, list)
    result: list[dict[str, object]] = []
    for block in raw_blocks:
        assert isinstance(block, dict)
        raw_minis = block["minis"]
        assert isinstance(raw_minis, list)
        result.extend(raw_minis)
    return result


def test_pack_has_four_blocks_with_six_minis_each(pack: dict[str, object]) -> None:
    assert pack["pack_id"] == "A1-P01"
    assert pack["level"] == "A1"

    raw_blocks = pack["blocks"]
    assert isinstance(raw_blocks, list)
    assert len(raw_blocks) == 4

    for block in raw_blocks:
        assert isinstance(block, dict)
        assert len(block["minis"]) == 6

    assert len(_minis(pack)) == 24


def test_each_mini_uses_three_or_four_short_sourced_words(
    pack: dict[str, object],
) -> None:
    for mini in _minis(pack):
        raw_entries = mini["entries"]
        assert isinstance(raw_entries, list)
        assert 3 <= len(raw_entries) <= 4

        for entry in raw_entries:
            answer = str(entry["answer"])
            assert answer == answer.upper()
            assert answer.isalpha()
            assert 2 <= len(answer) <= 5
            assert entry["length"] == len(answer)
            assert isinstance(entry["row"], int) and entry["row"] >= 0
            assert isinstance(entry["col"], int) and entry["col"] >= 0
            assert str(entry["clue"]).strip()
            assert str(entry["source"]).strip()
            assert entry["direction"] in {"across", "down"}
            expected_orientation = (
                "horizontal" if entry["direction"] == "across" else "vertical"
            )
            assert entry["orientation"] == expected_orientation


def test_every_crossing_matches_and_layout_is_clean(pack: dict[str, object]) -> None:
    for mini in _minis(pack):
        grid_size = mini["grid_size"]
        assert isinstance(grid_size, dict)
        rows = int(grid_size["rows"])
        cols = int(grid_size["cols"])

        entries = _entries(mini)
        validate_grid_data(rows, cols, entries)

        occupied: dict[tuple[int, int], str] = {}
        for entry in entries:
            for index, cell in enumerate(_cells_ordered(entry)):
                letter = entry.answer[index]
                assert 0 <= cell[0] < rows
                assert 0 <= cell[1] < cols
                assert occupied.setdefault(cell, letter) == letter

        expected_blocked = [
            [row, col]
            for row in range(rows)
            for col in range(cols)
            if (row, col) not in occupied
        ]
        assert mini["blocked_cells"] == expected_blocked

        word_cells = [_cells(entry) for entry in entries]
        for cells in word_cells:
            for row, col in cells:
                for neighbor in ((row + 1, col), (row, col + 1)):
                    if not any(neighbor in other for other in word_cells):
                        continue
                    assert any(
                        (row, col) in other and neighbor in other
                        for other in word_cells
                    ), f"Adyacencia invalida en {mini['mini_id']}"

        for index, cells in enumerate(word_cells):
            assert any(
                cells & other
                for other_index, other in enumerate(word_cells)
                if other_index != index
            ), f"Palabra desconectada en {mini['mini_id']}"

        connected = {0}
        pending = [0]
        while pending:
            current = pending.pop()
            for index, cells in enumerate(word_cells):
                if index not in connected and word_cells[current] & cells:
                    connected.add(index)
                    pending.append(index)
        assert connected == set(range(len(word_cells)))


def test_minis_inside_each_block_have_distinct_word_sets(
    pack: dict[str, object],
) -> None:
    raw_blocks = pack["blocks"]
    assert isinstance(raw_blocks, list)
    for block in raw_blocks:
        signatures = {
            frozenset(entry["answer"] for entry in mini["entries"])
            for mini in block["minis"]
        }
        assert len(signatures) == 6


def test_export_writes_syntactically_valid_json(
    pack: dict[str, object],
    tmp_path: Path,
) -> None:
    folder = export_pack(pack, tmp_path)
    assert folder == tmp_path / "A1" / "pack_01"

    manifest = json.loads((folder / "pack.json").read_text(encoding="utf-8"))
    assert manifest["pack_id"] == "A1-P01"
    assert len(manifest["blocks"]) == 4

    total = 0
    for block_summary in manifest["blocks"]:
        block_path = folder / block_summary["file"]
        block = json.loads(block_path.read_text(encoding="utf-8"))
        assert block_summary["mini_count"] == len(block["minis"]) == 6
        total += len(block["minis"])

    assert total == 24

    for path in folder.glob("*.json"):
        data = json.loads(path.read_text(encoding="utf-8"))
        assert json.loads(json.dumps(data, ensure_ascii=False)) == data


def test_generation_is_deterministic() -> None:
    first = build_pack(A1_PACK_1, seed=2026)
    second = build_pack(A1_PACK_1, seed=2026)
    assert first == second


def test_committed_pack_matches_regeneration(
    pack: dict[str, object],
    tmp_path: Path,
) -> None:
    generated = export_pack(pack, tmp_path)
    assert COMMITTED_PACK_DIR.is_dir()

    generated_files = {path.name for path in generated.glob("*.json")}
    committed_files = {path.name for path in COMMITTED_PACK_DIR.glob("*.json")}
    assert generated_files == committed_files

    for name in generated_files:
        generated_data = json.loads(
            (generated / name).read_text(encoding="utf-8")
        )
        committed_data = json.loads(
            (COMMITTED_PACK_DIR / name).read_text(encoding="utf-8")
        )
        assert generated_data == committed_data


def test_validator_rejects_duplicate_minis(pack: dict[str, object]) -> None:
    broken = copy.deepcopy(pack)
    block = broken["blocks"][0]
    block["minis"][1] = copy.deepcopy(block["minis"][0])

    with pytest.raises(ValueError, match="repetidos"):
        validate_pack(broken)
