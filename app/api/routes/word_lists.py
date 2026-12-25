from __future__ import annotations

import re
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import delete, select
from sqlalchemy.orm import Session

from app.api.deps import (
    get_current_user,
    require_teacher,
    role_value,
)
from app.api.routes.puzzles import puzzle_detail_response
from app.db.database import get_db
from app.schemas.puzzle import PuzzleDetailResponse
from app.schemas.word_list import (
    WordInput,
    WordListCreate,
    WordListResponse,
    WordListSummary,
    WordListUpdate,
)
from app.services.grid_generator import GridGenerationError, generate_puzzle
from app.services.word_list_sync import (
    GLOBAL_MAX_WORDS,
    generation_words,
    list_title_pattern,
    resolve_or_create_words,
    sync_puzzles_for_word_list,
    to_word_list_response,
    to_word_list_summary,
)
from models import (
    Classroom,
    Level,
    Puzzle,
    PuzzleDirection,
    PuzzleWord,
    User,
    WordList,
    classroom_word_lists,
    student_classrooms,
)

router = APIRouter()


def is_stale_global_list_puzzle(puzzle: Puzzle) -> bool:
    """Detecta crucigramas públicos de lista global que superan el límite de palabras."""
    title = (puzzle.title or "").strip()
    return (
        puzzle.classroom_id is None
        and re.search(r"\(lista\s+\d+\)(?:\s*#\d+)?\s*$", title) is not None
        and len(puzzle.puzzle_words) > GLOBAL_MAX_WORDS
    )


def _not_found() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Aula o lista no encontrada.",
    )


def _resolve_or_create_words(
    db: Session,
    word_ids: list[int],
    word_inputs: list[WordInput],
):
    try:
        return resolve_or_create_words(db, word_ids, word_inputs)
    except LookupError as exc:
        missing = list(exc.args[0]) if exc.args else []
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Palabras no encontradas: {missing}.",
        ) from exc


def _get_classroom_word_list(
    db: Session,
    classroom_id: int,
    word_list_id: int,
    teacher_id: int,
) -> WordList:
    """Busca una lista propia vinculada al aula por origen o tabla puente."""
    word_list = db.scalar(
        select(WordList).where(
            WordList.id == word_list_id,
            WordList.teacher_id == teacher_id,
        )
    )
    if word_list is None:
        raise _not_found()
    if word_list.classroom_id == classroom_id:
        return word_list
    assigned = db.scalar(
        select(classroom_word_lists.c.word_list_id).where(
            classroom_word_lists.c.classroom_id == classroom_id,
            classroom_word_lists.c.word_list_id == word_list_id,
        )
    )
    if assigned is None:
        raise _not_found()
    return word_list


def _unique_puzzle_title(db: Session, word_list: WordList, level: Level) -> str:
    """Genera un título legible sin chocar con la restricción título+nivel."""
    base = (word_list.name.strip() or "Lista personalizada")[:96]
    suffix = f" (lista {word_list.id})"
    candidate = f"{base}{suffix}"
    index = 2
    while (
        db.scalar(
            select(Puzzle.id).where(
                Puzzle.title == candidate,
                Puzzle.level == level,
            )
        )
        is not None
    ):
        candidate = f"{base}{suffix} #{index}"
        index += 1
    return candidate


def _puzzles_for_word_list(
    db: Session,
    word_list: WordList,
    *,
    classroom_id: int | None = None,
) -> list[Puzzle]:
    """Localiza puzzles ligados a una lista por convención de título + scope."""
    pattern = list_title_pattern(word_list.id)
    scope = word_list.classroom_id if classroom_id is None else classroom_id
    query = select(Puzzle).where(Puzzle.classroom_id == scope)
    puzzles = db.scalars(query.order_by(Puzzle.id)).all()
    return [puzzle for puzzle in puzzles if pattern.search((puzzle.title or "").strip())]


def _sync_puzzles_for_word_list(
    db: Session,
    word_list: WordList,
    *,
    classroom_id: int | None = None,
) -> None:
    """Regenera o limpia snapshots puzzle_words cuando cambia la lista."""
    scope = word_list.classroom_id if classroom_id is None else classroom_id
    sync_puzzles_for_word_list(
        db,
        word_list,
        classroom_id_scope=scope,
        max_words=GLOBAL_MAX_WORDS,
    )


def _create_puzzle_from_word_list(
    db: Session,
    word_list: WordList,
    *,
    reuse_existing: bool = False,
    classroom_id: int | None = None,
) -> PuzzleDetailResponse:
    """Crea un crucigrama local a partir de una lista del banco propio."""
    scope = word_list.classroom_id if classroom_id is None else classroom_id
    max_words = GLOBAL_MAX_WORDS
    try:
        generated = generate_puzzle(generation_words(word_list, max_words=max_words))
    except GridGenerationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    _sync_puzzles_for_word_list(db, word_list, classroom_id=scope)
    if reuse_existing:
        reusable = [
            puzzle
            for puzzle in _puzzles_for_word_list(db, word_list, classroom_id=scope)
            if len(puzzle.puzzle_words) <= GLOBAL_MAX_WORDS
        ]
        if reusable:
            db.commit()
            db.refresh(reusable[0])
            return puzzle_detail_response(reusable[0])

    puzzle = Puzzle(
        title=_unique_puzzle_title(db, word_list, generated.level),
        theme=generated.theme,
        level=generated.level,
        rows=generated.rows,
        cols=generated.cols,
        classroom_id=scope,
    )
    db.add(puzzle)
    db.flush()
    for entry in generated.entries:
        db.add(
            PuzzleWord(
                puzzle_id=puzzle.id,
                word_id=entry.word_id,
                answer=entry.answer,
                clue_text=entry.clue_text,
                static_hint=entry.static_hint,
                audio_url=None,
                number=entry.number,
                direction=PuzzleDirection(entry.direction),
                row=entry.row,
                col=entry.col,
            )
        )
    db.commit()
    db.refresh(puzzle)
    return puzzle_detail_response(puzzle)


def _get_owned_classroom(
    db: Session,
    classroom_id: int,
    user: User,
) -> Classroom:
    """Devuelve un aula editable por el docente dueño."""
    classroom = db.scalar(
        select(Classroom).where(
            Classroom.id == classroom_id,
            Classroom.teacher_id == user.id,
        )
    )
    if classroom is None:
        raise _not_found()
    return classroom


def _has_classroom_access(db: Session, classroom_id: int, user: User) -> bool:
    """Verifica propiedad docente o pertenencia estudiantil."""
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
    return (
        db.scalar(
            select(student_classrooms.c.student_id).where(
                student_classrooms.c.classroom_id == classroom_id,
                student_classrooms.c.student_id == user.id,
            )
        )
        is not None
    )


@router.post(
    "/classrooms/{classroom_id}/word-lists",
    response_model=WordListResponse,
    status_code=status.HTTP_201_CREATED,
)
def create_word_list(
    classroom_id: int,
    payload: WordListCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_teacher)],
) -> WordListResponse:
    """Crea una lista docente y la asocia a un aula propia."""
    classroom = _get_owned_classroom(db, classroom_id, current_user)
    word_list = WordList(
        name=payload.name,
        description=payload.description,
        teacher_id=current_user.id,
        classroom_id=classroom.id,
        words=_resolve_or_create_words(db, payload.word_ids, payload.words),
    )
    db.add(word_list)
    db.flush()
    db.execute(
        classroom_word_lists.insert().values(
            classroom_id=classroom.id,
            word_list_id=word_list.id,
        )
    )
    db.commit()
    db.refresh(word_list)
    return to_word_list_response(word_list)


@router.patch(
    "/classrooms/{classroom_id}/word-lists/{word_list_id}",
    response_model=WordListResponse,
)
def update_word_list(
    classroom_id: int,
    word_list_id: int,
    payload: WordListUpdate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_teacher)],
) -> WordListResponse:
    """Edita nombre, descripción o palabras de una lista propia del aula."""
    classroom = _get_owned_classroom(db, classroom_id, current_user)
    word_list = _get_classroom_word_list(db, classroom.id, word_list_id, current_user.id)

    provided = payload.model_fields_set
    if "name" in provided:
        if payload.name is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="El nombre de la lista no puede quedar vacío.",
            )
        word_list.name = payload.name
    if "description" in provided:
        word_list.description = payload.description
    words_changed = "word_ids" in provided or "words" in provided
    if words_changed:
        word_list.words = _resolve_or_create_words(
            db,
            payload.word_ids or [],
            payload.words or [],
        )
        scopes = {word_list.classroom_id} if word_list.classroom_id is not None else set()
        scopes.update(
            db.scalars(
                select(classroom_word_lists.c.classroom_id).where(
                    classroom_word_lists.c.word_list_id == word_list.id
                )
            ).all()
        )
        for scope in scopes:
            if scope is not None:
                _sync_puzzles_for_word_list(db, word_list, classroom_id=scope)

    db.commit()
    db.refresh(word_list)
    return to_word_list_response(word_list)


@router.delete(
    "/classrooms/{classroom_id}/word-lists/{word_list_id}",
    response_class=Response,
    status_code=status.HTTP_204_NO_CONTENT,
)
def delete_word_list(
    classroom_id: int,
    word_list_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_teacher)],
) -> Response:
    """Borra una lista propia del docente y sus vínculos/puzzles asociados."""
    _get_owned_classroom(db, classroom_id, current_user)
    word_list = db.get(WordList, word_list_id)
    if word_list is None or word_list.teacher_id != current_user.id:
        raise _not_found()

    pattern = list_title_pattern(word_list.id)
    puzzle_ids = [
        puzzle.id
        for puzzle in db.scalars(
            select(Puzzle).where(Puzzle.classroom_id == classroom_id).order_by(Puzzle.id)
        ).all()
        if pattern.search((puzzle.title or "").strip())
    ]
    if puzzle_ids:
        db.execute(delete(PuzzleWord).where(PuzzleWord.puzzle_id.in_(puzzle_ids)))
        db.execute(delete(Puzzle).where(Puzzle.id.in_(puzzle_ids)))
    db.execute(
        delete(classroom_word_lists).where(classroom_word_lists.c.word_list_id == word_list.id)
    )
    db.delete(word_list)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/classrooms/{classroom_id}/word-lists/{word_list_id}/puzzles",
    response_model=PuzzleDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def generate_puzzle_from_word_list(
    classroom_id: int,
    word_list_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_teacher)],
) -> PuzzleDetailResponse:
    """Genera un crucigrama local a partir de una lista del aula."""
    classroom = _get_owned_classroom(db, classroom_id, current_user)
    word_list = _get_classroom_word_list(db, classroom.id, word_list_id, current_user.id)

    return _create_puzzle_from_word_list(db, word_list, classroom_id=classroom.id)


@router.get(
    "/classrooms/{classroom_id}/word-lists",
    response_model=list[WordListResponse],
)
def list_word_lists(
    classroom_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> list[WordListResponse]:
    """Lista las listas visibles del aula para docente o alumno vinculado."""
    if not _has_classroom_access(db, classroom_id, current_user):
        raise _not_found()

    word_lists = db.scalars(
        select(WordList)
        .join(
            classroom_word_lists,
            classroom_word_lists.c.word_list_id == WordList.id,
        )
        .where(classroom_word_lists.c.classroom_id == classroom_id)
        .order_by(WordList.id)
    ).all()
    return [to_word_list_response(word_list) for word_list in word_lists]


@router.get("/word-lists", response_model=list[WordListSummary])
def list_available_word_lists(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_teacher)],
) -> list[WordListSummary]:
    """Lista las listas del docente para asignarlas a sus aulas."""
    word_lists = db.scalars(
        select(WordList)
        .where(WordList.teacher_id == current_user.id)
        .order_by(WordList.id)
    ).all()
    return [to_word_list_summary(word_list) for word_list in word_lists]


@router.get("/word-lists/global", response_model=list[WordListSummary])
def list_public_global_word_lists(
    db: Annotated[Session, Depends(get_db)],
) -> list[WordListSummary]:
    """Lista las listas globales para jugar sin iniciar sesión."""
    rows = db.scalars(
        select(WordList)
        .where(WordList.classroom_id.is_(None))
        .order_by(WordList.id.desc())
    ).all()
    return [to_word_list_summary(row) for row in rows]


@router.post(
    "/word-lists/global/{word_list_id}/puzzles",
    response_model=PuzzleDetailResponse,
    status_code=status.HTTP_201_CREATED,
)
def generate_public_global_list_puzzle(
    word_list_id: int,
    db: Annotated[Session, Depends(get_db)],
) -> PuzzleDetailResponse:
    """Genera un crucigrama público a partir de una lista global."""
    word_list = db.get(WordList, word_list_id)
    if word_list is None or word_list.classroom_id is not None:
        raise _not_found()
    return _create_puzzle_from_word_list(db, word_list, reuse_existing=True)


@router.get("/word-lists/{word_list_id}", response_model=WordListResponse)
def get_word_list(
    word_list_id: int,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_user)],
) -> WordListResponse:
    """Devuelve una lista personalizada accesible al usuario."""
    word_list = db.get(WordList, word_list_id)
    if word_list is None:
        raise _not_found()

    if role_value(current_user) == "teacher":
        if word_list.teacher_id != current_user.id:
            raise _not_found()
        return to_word_list_response(word_list)

    classroom_ids = set(
        db.scalars(
            select(classroom_word_lists.c.classroom_id).where(
                classroom_word_lists.c.word_list_id == word_list_id
            )
        ).all()
    )
    if word_list.classroom_id is not None:
        classroom_ids.add(word_list.classroom_id)
    if not any(
        _has_classroom_access(db, classroom_id, current_user)
        for classroom_id in classroom_ids
    ):
        raise _not_found()

    return to_word_list_response(word_list)
