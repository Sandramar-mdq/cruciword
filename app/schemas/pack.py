from __future__ import annotations

from typing import Literal

from pydantic import BaseModel

from app.schemas.puzzle import ClueSchema, PlacementSchema


class PackBlockSummary(BaseModel):
    """Resumen ligero de un bloque de minicrucigramas."""

    block_id: str
    title: str
    theme: str
    order: int
    description: str
    mini_count: int


class PackSummary(BaseModel):
    """Pack disponible para práctica, sin rutas internas."""

    pack_id: str
    level: Literal["A1", "A2", "B1", "B2", "C1"]
    title: str
    version: int
    blocks: list[PackBlockSummary]


class PackEntrySchema(BaseModel):
    """Palabra de un mini sin revelar su respuesta."""

    number: int
    direction: Literal["across", "down"]
    orientation: Literal["horizontal", "vertical"] | None = None
    row: int
    col: int
    length: int
    clue: str
    example: str | None = None
    source: str | None = None
    static_hint: str | None = None
    synonym_hint: str | None = None


class PackMiniSchema(BaseModel):
    """Minicrucigrama jugable listo para el motor de grilla."""

    mini_id: str
    title: str
    level: Literal["A1", "A2", "B1", "B2", "C1"]
    theme: str
    grid_size: dict[str, int]
    blocked_cells: list[list[int]]
    entries: list[PackEntrySchema]
    clues: list[ClueSchema]
    placements: list[PlacementSchema]


class PackBlockDetail(BaseModel):
    """Bloque completo con sus minis jugables."""

    pack_id: str
    block_id: str
    level: Literal["A1", "A2", "B1", "B2", "C1"]
    title: str
    theme: str
    order: int
    description: str
    minis: list[PackMiniSchema]
