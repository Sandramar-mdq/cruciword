from __future__ import annotations

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, model_validator

PracticeSource = Literal["puzzles", "packs"]
PracticeLevel = Literal["A1", "A2", "B1", "B2", "C1"]


class PracticeSelection(BaseModel):
    """Identifica la partida que el usuario quiere retomar."""

    item_key: str | None = Field(default=None, min_length=1, max_length=160)
    source: PracticeSource
    level: PracticeLevel | None = None
    puzzle_id: int | None = Field(default=None, ge=1)
    pack_id: str | None = Field(default=None, max_length=64)
    block_id: str | None = Field(default=None, max_length=64)
    mini_id: str | None = Field(default=None, max_length=64)
    updated_at: datetime | None = None

    @model_validator(mode="after")
    def validate_selection(self) -> PracticeSelection:
        """Exige las coordenadas completas segun el tipo de practica."""
        if self.source == "puzzles":
            if self.puzzle_id is None:
                raise ValueError("Elegi un crucigrama para guardar el avance.")
        elif not (self.pack_id and self.block_id and self.mini_id):
            raise ValueError("Elegi un mini de pack para guardar el avance.")
        return self


class PracticeStatePayload(BaseModel):
    """Avance local que se sincroniza sin bloquear la practica offline."""

    selection: PracticeSelection
    snapshot: dict[str, Any] = Field(default_factory=dict)
    client_updated_at: datetime | None = None


class PracticeStateResponse(BaseModel):
    """Ultima partida guardada por la cuenta autenticada."""

    selection: PracticeSelection
    snapshot: dict[str, Any] = Field(default_factory=dict)
    updated_at: datetime


__all__ = [
    "PracticeLevel",
    "PracticeSelection",
    "PracticeSource",
    "PracticeStatePayload",
    "PracticeStateResponse",
]
