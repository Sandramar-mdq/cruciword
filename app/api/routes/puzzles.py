from __future__ import annotations

import re
from datetime import datetime, timezone
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import (
    get_current_user,
    get_optional_current_user,
    role_value,
)
from app.db.database import get_db
from app.schemas.puzzle import (
    CheckResultResponse,
    CheckSubmit,
    ClueSchema,
    PlacementSchema,
    ProgressResultResponse,
    ProgressSubmit,
    PuzzleDetailResponse,
    PuzzleSummary,
    RetentionResultResponse,
    RetentionSubmit,
)
from app.services.grid_service import puzzle_grid_data
from app.services.puzzle_service import check_answers, evaluate_progress
from app.services.word_list_sync import resync_stale_classroom_list_puzzle
from models import (
    Classroom,
    Level,
    Puzzle,
    User,
    UserProgress,
    student_classrooms,
)

router = APIRouter()
GLOBAL_HISTORY_TITLE_PATTERN = re.compile(r"^Historial\s*#\d+\s*$", re.IGNORECASE)


def _display_title(puzzle: Puzzle) -> str:
    """Muestra nombre tem?tico para globales legacy con t?tulo gen?rico."""
    title = (puzzle.title or "").strip()
    if (
        puzzle.classroom_id is None
        and GLOBAL_HISTORY_TITLE_PATTERN.match(title)
        and (puzzle.theme or "").strip()
    ):
        return puzzle.theme.strip()
    return title or (puzzle.theme or "").strip() or f"Crucigrama #{puzzle.id}"


def _grid_size(grid_data: dict[str, object]) -> dict[str, int]:
    """Extrae rows y cols del resumen de grilla."""
    raw = grid_data.get("grid_size")
    if isinstance(raw, dict):
        rows = raw.get("rows")
        cols = raw.get("cols")
        if isinstance(rows, int) and isinstance(cols, int):
            return {"rows": rows, "cols": cols}
    return {"rows": 0, "cols": 0}


def _blocked_cells(grid_data: dict[str, object]) -> list[list[int]]:
    """Extrae las celdas bloqueadas como pares fila/columna."""
    raw = grid_data.get("blocked_cells")
    cells: list[list[int]] = []
    if isinstance(raw, list):
        for pair in raw:
            if isinstance(pair, list) and len(pair) == 2:
                row, col = pair
                if isinstance(row, int) and isinstance(col, int):
                    cells.append([row, col])
    return cells


def _clues(grid_data: dict[str, object]) -> list[ClueSchema]:
    """Convierte pistas al contrato unificado sin exponer respuestas."""
    raw = grid_data.get("clues")
    clues: list[ClueSchema] = []
    if isinstance(raw, list):
        for item in raw:
            if not isinstance(item, dict):
                continue
            number = item.get("number")
            direction = item.get("direction")
            length = item.get("length")
            if not isinstance(number, int) or direction not in {"across", "down"} or not isinstance(length, int):
                continue

            definition = item.get("definition")
            clue_text = item.get("clue_text")
            if not isinstance(definition, str):
                definition = clue_text if isinstance(clue_text, str) else ""
            if not isinstance(clue_text, str):
                clue_text = definition
            if not definition.strip():
                # No inventar texto: si no hay definición, omitimos la pista rota.
                continue

            hint = item.get("hint")
            static_hint = item.get("static_hint")
            synonym_hint = item.get("synonym_hint")
            if not isinstance(hint, str):
                hint = synonym_hint if isinstance(synonym_hint, str) else (
                    static_hint if isinstance(static_hint, str) else None
                )

            example = item.get("example")
            audio_url = item.get("audio_url")
            origin = item.get("origin")
            lineage = item.get("lineage")
            clues.append(
                ClueSchema(
                    number=number,
                    direction=direction,
                    answer=None,  # nunca exponer solución en detalle
                    definition=definition,
                    hint=hint if isinstance(hint, str) and hint.strip() else None,
                    example=example if isinstance(example, str) and example.strip() else None,
                    origin=origin if isinstance(origin, dict) else {},
                    lineage=lineage if isinstance(lineage, dict) else {},
                    clue_text=clue_text,
                    static_hint=static_hint if isinstance(static_hint, str) else None,
                    synonym_hint=synonym_hint if isinstance(synonym_hint, str) else None,
                    audio_url=audio_url if isinstance(audio_url, str) else None,
                    length=length,
                )
            )
    return clues


def _placements(grid_data: dict[str, object]) -> list[PlacementSchema]:
    """Extrae las posiciones de palabras sin incluir sus respuestas."""
    raw = grid_data.get("placements")
    placements: list[PlacementSchema] = []
    if isinstance(raw, list):
        for item in raw:
            if not isinstance(item, dict):
                continue
            clue_key = item.get("clue_key")
            row = item.get("row")
            col = item.get("col")
            direction = item.get("direction")
            if (
                isinstance(clue_key, str)
                and isinstance(row, int)
                and isinstance(col, int)
                and direction in {"across", "down"}
            ):
                placements.append(
                    PlacementSchema(
                        clue_key=clue_key,
                        row=row,
                        col=col,
                        direction=direction,
                    )
                )
    return placements


def _get_puzzle_or_404(db: Session, puzzle_id: int) -> Puzzle:
    """Devuelve un crucigrama o lanza 404."""
    puzzle = db.get(Puzzle, puzzle_id)
    if puzzle is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Crucigrama no encontrado.",
        )
    return puzzle


def _has_classroom_access(db: Session, classroom_id: int, user: User) -> bool:
    """Permite paso a admin, docente dueño o alumno matriculado."""
    if role_value(user) == "teacher":
        return (
            db.scalar(
                select(Classroom.id).where(
                    Classroom.id == classroom_id,
                    Classroom.teacher_id == user.id,
                )
            )
            is not None
        )
    if role_value(user) == "student":
        return (
            db.scalar(
                select(student_classrooms.c.student_id).where(
                    student_classrooms.c.classroom_id == classroom_id,
                    student_classrooms.c.student_id == user.id,
                )
            )
            is not None
        )
    return False


def _ensure_puzzle_access(db: Session, puzzle: Puzzle, user: User | None) -> None:
    """Protege los crucigramas de aula sin bloquear los crucigramas públicos."""
    if puzzle.classroom_id is None:
        return
    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Inicia sesión para jugar el crucigrama de tu aula.",
            headers={"WWW-Authenticate": "Bearer"},
        )
    if not _has_classroom_access(db, puzzle.classroom_id, user):
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Crucigrama no encontrado.",
        )


def _load_accessible_puzzle(
    db: Session,
    puzzle_id: int,
    current_user: User | None,
) -> Puzzle:
    """Carga un puzzle accesible y resincroniza listas de aula con más de 5 palabras."""
    puzzle = _get_puzzle_or_404(db, puzzle_id)
    _ensure_puzzle_access(db, puzzle, current_user)
    if resync_stale_classroom_list_puzzle(db, puzzle):
        db.commit()
        db.refresh(puzzle)
    return puzzle


def puzzle_detail_response(puzzle: Puzzle) -> PuzzleDetailResponse:
    """Convierte las palabras relacionales a la respuesta detallada."""
    grid_data = puzzle_grid_data(puzzle)
    return PuzzleDetailResponse(
        id=puzzle.id,
        title=_display_title(puzzle),
        cefr_level=getattr(puzzle.level, "value", puzzle.level),
        classroom_id=puzzle.classroom_id,
        grid_size=_grid_size(grid_data),
        blocked_cells=_blocked_cells(grid_data),
        clues=_clues(grid_data),
        placements=_placements(grid_data),
    )


def _get_or_create_progress(db: Session, user_id: int, puzzle_id: int) -> UserProgress:
    """Obtiene o crea el progreso único de un usuario para un crucigrama."""
    progress = db.scalar(
        select(UserProgress).where(
            UserProgress.user_id == user_id,
            UserProgress.puzzle_id == puzzle_id,
        )
    )
    if progress is None:
        progress = UserProgress(user_id=user_id, puzzle_id=puzzle_id)
        db.add(progress)
    return progress


@router.get("", response_model=list[PuzzleSummary])
def list_puzzles(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
    cefr_level: Level | None = None,
    classroom_id: int | None = None,
) -> list[PuzzleSummary]:
    """Lista crucigramas públicos o los de un aula accesible para el usuario."""
    query = select(Puzzle)
    if cefr_level is not None:
        query = query.where(Puzzle.level == cefr_level)
    if classroom_id is None:
        query = query.where(Puzzle.classroom_id.is_(None))
    else:
        if classroom_id <= 0:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Aula no encontrada.",
            )
        if current_user is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="Inicia sesión para ver los crucigramas de tu aula.",
                headers={"WWW-Authenticate": "Bearer"},
            )
        if not _has_classroom_access(db, classroom_id, current_user):
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Aula no encontrada.",
            )
        query = query.where(Puzzle.classroom_id == classroom_id)

    puzzles = db.scalars(query.order_by(Puzzle.id)).all()
    return [
        PuzzleSummary(
            id=puzzle.id,
            title=_display_title(puzzle),
            theme=puzzle.theme,
            cefr_level=getattr(puzzle.level, "value", puzzle.level),
            classroom_id=puzzle.classroom_id,
        )
        for puzzle in puzzles
    ]


@router.get("/{puzzle_id}", response_model=PuzzleDetailResponse)
def get_puzzle(
    puzzle_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
) -> PuzzleDetailResponse:
    """Devuelve grilla, tamaño, celdas bloqueadas y pistas estáticas."""
    puzzle = _load_accessible_puzzle(db, puzzle_id, current_user)
    return puzzle_detail_response(puzzle)


@router.post("/{puzzle_id}/check", response_model=CheckResultResponse)
def check_puzzle(
    puzzle_id: int,
    payload: CheckSubmit,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User | None, Depends(get_optional_current_user)],
) -> CheckResultResponse:
    """Verifica letras y palabras sin iniciar sesión ni guardar respuestas."""
    puzzle = _load_accessible_puzzle(db, puzzle_id, current_user)
    return check_answers(puzzle_grid_data(puzzle), payload.answers)


@router.post("/{puzzle_id}/progress", response_model=ProgressResultResponse)
def submit_progress(
    puzzle_id: int,
    payload: ProgressSubmit,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> ProgressResultResponse:
    """Valida respuestas, guarda el progreso y devuelve feedback amable."""
    puzzle = _load_accessible_puzzle(db, puzzle_id, current_user)
    progress = _get_or_create_progress(db, current_user.id, puzzle_id)
    previous_best = progress.score or 0

    result = evaluate_progress(
        puzzle_grid_data(puzzle),
        payload.answers,
        payload.hints_used,
        payload.power_mode_used,
        previous_best,
    )

    progress.is_completed = bool(progress.is_completed) or result.completed
    progress.score = result.best_score
    progress.hints_used = payload.hints_used
    progress.power_badge_earned = bool(progress.power_badge_earned) or result.power_badge_earned
    db.commit()

    return result


@router.post("/{puzzle_id}/retention", response_model=RetentionResultResponse)
def submit_retention(
    puzzle_id: int,
    payload: RetentionSubmit,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> RetentionResultResponse:
    """Registra un repaso sin pistas sin alterar el progreso normal."""
    puzzle = _load_accessible_puzzle(db, puzzle_id, current_user)
    result = evaluate_progress(puzzle_grid_data(puzzle), payload.answers)
    score = len(result.correct_words)

    progress = _get_or_create_progress(db, current_user.id, puzzle_id)
    progress.retention_score = score
    progress.retention_completed_at = datetime.now(timezone.utc)
    db.commit()

    return RetentionResultResponse(
        completed=result.completed,
        correct_words=result.correct_words,
        incorrect_words=result.incorrect_words,
        score=score,
        message=result.message,
    )
