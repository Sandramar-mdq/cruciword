from __future__ import annotations

import json
import re
from pathlib import Path
from typing import Any

PACKS_ROOT = Path(__file__).resolve().parents[1] / "data" / "packs"
_ID_PATTERN = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_-]{0,63}$")
_LEVELS = frozenset({"A1", "A2", "B1", "B2", "C1"})
_ENTRY_KEYS = (
    "number",
    "direction",
    "orientation",
    "row",
    "col",
    "length",
    "clue",
    "example",
    "source",
    "static_hint",
    "synonym_hint",
)
_CLUE_KEYS = (
    "number",
    "direction",
    "clue_text",
    "static_hint",
    "synonym_hint",
    "audio_url",
    "length",
)
_PLACEMENT_KEYS = ("clue_key", "row", "col", "direction")


class PackNotFoundError(LookupError):
    """Indica que un pack, bloque o mini no existe o no es válido."""


def _valid_id(value: object) -> bool:
    return isinstance(value, str) and _ID_PATTERN.fullmatch(value) is not None


def _load_json(path: Path) -> dict[str, Any]:
    try:
        with path.open(encoding="utf-8") as handle:
            payload = json.load(handle)
    except (OSError, ValueError) as exc:
        raise PackNotFoundError("Pack no encontrado.") from exc
    if not isinstance(payload, dict):
        raise PackNotFoundError("Pack no encontrado.")
    return payload


def _manifest_paths() -> list[Path]:
    if not PACKS_ROOT.is_dir():
        return []
    return sorted(PACKS_ROOT.glob("**/pack.json"))


def _iter_manifests() -> list[tuple[Path, dict[str, Any]]]:
    manifests: list[tuple[Path, dict[str, Any]]] = []
    for path in _manifest_paths():
        try:
            manifest = _load_json(path)
        except PackNotFoundError:
            continue
        if not _valid_id(manifest.get("pack_id")):
            continue
        if manifest.get("level") not in _LEVELS:
            continue
        manifests.append((path, manifest))
    return manifests


def _block_summary(block: object) -> dict[str, Any] | None:
    if not isinstance(block, dict):
        return None
    block_id = block.get("block_id")
    if not _valid_id(block_id):
        return None
    try:
        order = int(block.get("order", 0))
        mini_count = int(block.get("mini_count", 0))
    except (TypeError, ValueError):
        return None
    title = block.get("title")
    theme = block.get("theme")
    description = block.get("description")
    if not all(isinstance(value, str) for value in (title, theme, description)):
        return None
    return {
        "block_id": block_id,
        "title": title,
        "theme": theme,
        "order": order,
        "description": description,
        "mini_count": mini_count,
    }


def _pack_summary(manifest: dict[str, Any]) -> dict[str, Any]:
    raw_blocks = manifest.get("blocks")
    blocks = []
    if isinstance(raw_blocks, list):
        for raw_block in raw_blocks:
            summary = _block_summary(raw_block)
            if summary is not None:
                blocks.append(summary)
    blocks.sort(key=lambda item: item["order"])
    return {
        "pack_id": manifest["pack_id"],
        "level": manifest["level"],
        "title": str(manifest.get("title", manifest["pack_id"])),
        "version": int(manifest.get("version", 1)),
        "blocks": blocks,
    }


def list_packs() -> list[dict[str, Any]]:
    """Lista los packs disponibles sin exponer rutas internas."""
    return [_pack_summary(manifest) for _, manifest in _iter_manifests()]


def _block_file(pack_dir: Path, filename: object) -> Path:
    if (
        not isinstance(filename, str)
        or not filename
        or Path(filename).name != filename
        or Path(filename).suffix.lower() != ".json"
    ):
        raise PackNotFoundError("Bloque no encontrado.")
    base = pack_dir.resolve()
    candidate = (base / filename).resolve()
    if candidate.parent != base or not candidate.is_file():
        raise PackNotFoundError("Bloque no encontrado.")
    return candidate


def _get_block_payload(
    pack_id: str,
    block_id: str,
) -> tuple[dict[str, Any], dict[str, Any], dict[str, Any]]:
    if not _valid_id(pack_id) or not _valid_id(block_id):
        raise PackNotFoundError("Bloque no encontrado.")

    for manifest_path, manifest in _iter_manifests():
        if manifest.get("pack_id") != pack_id:
            continue
        raw_blocks = manifest.get("blocks")
        if not isinstance(raw_blocks, list):
            raise PackNotFoundError("Bloque no encontrado.")
        for raw_block in raw_blocks:
            summary = _block_summary(raw_block)
            if summary is None or summary["block_id"] != block_id:
                continue
            if not isinstance(raw_block, dict):
                raise PackNotFoundError("Bloque no encontrado.")
            payload = _load_json(
                _block_file(manifest_path.parent, raw_block.get("file"))
            )
            if payload.get("block_id") != block_id:
                raise PackNotFoundError("Bloque no encontrado.")
            return manifest, summary, payload

    raise PackNotFoundError("Bloque no encontrado.")


def _sanitize_entry(entry: object) -> dict[str, Any] | None:
    if not isinstance(entry, dict):
        return None
    number = entry.get("number")
    direction = entry.get("direction")
    row = entry.get("row")
    col = entry.get("col")
    length = entry.get("length")
    clue = entry.get("clue")
    if (
        not isinstance(number, int)
        or direction not in {"across", "down"}
        or not isinstance(row, int)
        or not isinstance(col, int)
        or not isinstance(length, int)
        or not isinstance(clue, str)
    ):
        return None
    return {key: entry.get(key) for key in _ENTRY_KEYS}


def _sanitize_clue(clue: object) -> dict[str, Any] | None:
    if not isinstance(clue, dict):
        return None
    number = clue.get("number")
    direction = clue.get("direction")
    clue_text = clue.get("clue_text")
    length = clue.get("length")
    if (
        not isinstance(number, int)
        or direction not in {"across", "down"}
        or not isinstance(clue_text, str)
        or not isinstance(length, int)
    ):
        return None
    data = {key: clue.get(key) for key in _CLUE_KEYS}
    definition = clue.get("definition")
    if not isinstance(definition, str) or not definition.strip():
        definition = clue_text
    data["definition"] = definition
    synonym_hint = clue.get("synonym_hint")
    static_hint = clue.get("static_hint")
    hint = clue.get("hint")
    if not isinstance(hint, str) or not hint.strip():
        if isinstance(synonym_hint, str) and synonym_hint.strip():
            hint = synonym_hint
        elif isinstance(static_hint, str) and static_hint.strip() and static_hint.strip() != definition.strip():
            hint = static_hint
        else:
            hint = None
    data["hint"] = hint
    data["example"] = clue.get("example") if isinstance(clue.get("example"), str) and str(clue.get("example")).strip() else None
    data["clue_text"] = clue_text
    if isinstance(static_hint, str):
        data["static_hint"] = static_hint
    if isinstance(synonym_hint, str):
        data["synonym_hint"] = synonym_hint
    return data


def _sanitize_placement(placement: object) -> dict[str, Any] | None:
    if not isinstance(placement, dict):
        return None
    clue_key = placement.get("clue_key")
    row = placement.get("row")
    col = placement.get("col")
    direction = placement.get("direction")
    if (
        not isinstance(clue_key, str)
        or not isinstance(row, int)
        or not isinstance(col, int)
        or direction not in {"across", "down"}
    ):
        return None
    return {key: placement.get(key) for key in _PLACEMENT_KEYS}


def _sanitize_mini(mini: object) -> dict[str, Any] | None:
    if not isinstance(mini, dict) or not _valid_id(mini.get("mini_id")):
        return None
    raw_entries = mini.get("entries")
    entries = (
        [
            entry
            for raw_entry in raw_entries
            if (entry := _sanitize_entry(raw_entry)) is not None
        ]
        if isinstance(raw_entries, list)
        else []
    )
    raw_clues = mini.get("clues")
    clues = (
        [
            clue
            for raw_clue in raw_clues
            if (clue := _sanitize_clue(raw_clue)) is not None
        ]
        if isinstance(raw_clues, list)
        else []
    )
    raw_placements = mini.get("placements")
    placements = (
        [
            placement
            for raw_placement in raw_placements
            if (placement := _sanitize_placement(raw_placement)) is not None
        ]
        if isinstance(raw_placements, list)
        else []
    )
    return {
        "mini_id": mini["mini_id"],
        "title": str(mini.get("title", mini["mini_id"])),
        "level": str(mini.get("level", "A1")),
        "theme": str(mini.get("theme", "")),
        "grid_size": mini.get("grid_size", {"rows": 0, "cols": 0}),
        "blocked_cells": mini.get("blocked_cells", []),
        "entries": entries,
        "clues": clues,
        "placements": placements,
    }


def get_block(pack_id: str, block_id: str) -> dict[str, Any]:
    """Devuelve un bloque con sus minis jugables y sin soluciones."""
    manifest, summary, payload = _get_block_payload(pack_id, block_id)
    raw_minis = payload.get("minis")
    minis = (
        [
            mini
            for raw_mini in raw_minis
            if (mini := _sanitize_mini(raw_mini)) is not None
        ]
        if isinstance(raw_minis, list)
        else []
    )
    return {
        "pack_id": manifest["pack_id"],
        "block_id": summary["block_id"],
        "level": str(payload.get("level", manifest["level"])),
        "title": summary["title"],
        "theme": summary["theme"],
        "order": summary["order"],
        "description": summary["description"],
        "minis": minis,
    }


def get_mini_raw(pack_id: str, block_id: str, mini_id: str) -> dict[str, Any]:
    """Devuelve la fuente interna de un mini para verificar respuestas."""
    if not _valid_id(mini_id):
        raise PackNotFoundError("Mini no encontrado.")
    _, _, payload = _get_block_payload(pack_id, block_id)
    raw_minis = payload.get("minis")
    if isinstance(raw_minis, list):
        for raw_mini in raw_minis:
            if isinstance(raw_mini, dict) and raw_mini.get("mini_id") == mini_id:
                return raw_mini
    raise PackNotFoundError("Mini no encontrado.")
