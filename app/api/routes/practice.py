from __future__ import annotations

from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import get_current_user
from app.api.routes.word_lists import is_stale_global_list_puzzle
from app.db.database import get_db
from app.schemas.practice import (
    PracticeLevel,
    PracticeSelection,
    PracticeStatePayload,
    PracticeStateResponse,
)
from app.services import pack_service
from models import Level, Puzzle, User, UserPracticeState

router = APIRouter()
VALID_LEVELS = {level.value for level in Level}


def _canonical_key(selection: PracticeSelection) -> str:
    """Construye una clave estable independiente del origen local."""
    if selection.source == "puzzles":
        return f"puzzle:{selection.puzzle_id}"
    return f"pack:{selection.pack_id}:{selection.block_id}:{selection.mini_id}"


def _level(value: object) -> PracticeLevel | None:
    text = str(value) if value is not None else ""
    return text if text in VALID_LEVELS else None


def _validate_selection(selection: PracticeSelection, db: Session) -> PracticeLevel | None:
    """Comprueba que la partida elegida exista y devuelve su nivel."""
    if selection.source == "puzzles":
        puzzle = db.get(Puzzle, selection.puzzle_id)
        if puzzle is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Crucigrama no encontrado.",
            )
        if is_stale_global_list_puzzle(puzzle):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="El crucigrama de la lista global supera el máximo de 5 palabras.",
            )
        return _level(getattr(puzzle.level, "value", puzzle.level))

    try:
        mini = pack_service.get_mini_raw(
            str(selection.pack_id),
            str(selection.block_id),
            str(selection.mini_id),
        )
    except pack_service.PackNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Minicrucigrama no encontrado.",
        ) from exc
    return _level(mini.get("level"))


def _response(row: UserPracticeState) -> PracticeStateResponse:
    selection = PracticeSelection(
        item_key=row.item_key,
        source=row.source,
        level=_level(row.level),
        puzzle_id=row.puzzle_id,
        pack_id=row.pack_id,
        block_id=row.block_id,
        mini_id=row.mini_id,
        updated_at=row.updated_at,
    )
    return PracticeStateResponse(
        selection=selection,
        snapshot=row.snapshot or {},
        updated_at=row.updated_at,
    )


@router.get(
    "/me/practice",
    response_model=PracticeStateResponse | None,
)
def read_practice_state(
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> PracticeStateResponse | None:
    """Devuelve la ultima partida de la cuenta para retomarla sin friccion."""
    row = db.scalar(
        select(UserPracticeState)
        .where(UserPracticeState.user_id == current_user.id)
        .order_by(
            UserPracticeState.updated_at.desc(),
            UserPracticeState.id.desc(),
        )
        .limit(1)
    )
    if row is None:
        return None
    if row.source == "puzzles" and row.puzzle_id is not None:
        puzzle = db.get(Puzzle, row.puzzle_id)
        if puzzle is not None and is_stale_global_list_puzzle(puzzle):
            return None
    return _response(row)


@router.put(
    "/me/practice",
    response_model=PracticeStateResponse,
)
def save_practice_state(
    payload: PracticeStatePayload,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> PracticeStateResponse:
    """Guarda el avance como pull: sin bloqueos, cronometros ni castigos."""
    selection = payload.selection
    level = _validate_selection(selection, db)
    row = db.scalar(
        select(UserPracticeState)
        .where(UserPracticeState.user_id == current_user.id)
        .order_by(
            UserPracticeState.updated_at.desc(),
            UserPracticeState.id.desc(),
        )
        .limit(1)
    )
    if row is None:
        row = UserPracticeState(
            user_id=current_user.id,
            snapshot={},
        )

    row.item_key = _canonical_key(selection)
    row.source = selection.source
    row.level = level
    row.puzzle_id = selection.puzzle_id if selection.source == "puzzles" else None
    row.pack_id = selection.pack_id if selection.source == "packs" else None
    row.block_id = selection.block_id if selection.source == "packs" else None
    row.mini_id = selection.mini_id if selection.source == "packs" else None
    row.snapshot = payload.snapshot
    row.updated_at = datetime.now(timezone.utc)
    db.add(row)
    db.commit()
    db.refresh(row)
    return _response(row)


__all__ = ["router"]
