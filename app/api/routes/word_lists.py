from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.api.deps import (
    get_current_user,
    has_teacher_privileges,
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
    WordSummary,
)
from app.services.grid_generator import GridGenerationError, generate_puzzle
from models import (
    Classroom,
    Level,
    Puzzle,
    PuzzleDirection,
    PuzzleWord,
    User,
    Word,
    WordList,
    classroom_word_lists,
    student_classrooms,
)

router = APIRouter()


def _not_found() -> HTTPException:
    return HTTPException(
        status_code=status.HTTP_404_NOT_FOUND,
        detail="Aula o lista no encontrada.",
    )


def _resolve_words(db: Session, word_ids: list[int]) -> list[Word]:
    """Devuelve palabras existentes en el orden solicitado."""
    if not word_ids:
        return []

    found = {
        word.id: word
        for word in db.scalars(select(Word).where(Word.id.in_(word_ids))).all()
    }
    missing = [word_id for word_id in word_ids if word_id not in found]
    if missing:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Palabras no encontradas: {missing}.",
        )
    return [found[word_id] for word_id in word_ids]


def _resolve_or_create_words(
    db: Session,
    word_ids: list[int],
    word_inputs: list[WordInput],
) -> list[Word]:
    """Combina palabras del banco con nuevas palabras aportadas por el docente."""
    resolved = _resolve_words(db, word_ids)
    seen_ids = {word.id for word in resolved}
    result = list(resolved)

    for payload in word_inputs:
        level = Level(payload.level)
        word = db.scalar(
            select(Word).where(
                Word.word == payload.word,
                Word.level == level,
            )
        )
        if word is None:
            word = Word(
                word=payload.word,
                translation=payload.translation,
                level=level,
                theme=payload.theme,
                definition_en=payload.definition_en,
                synonym_hint=payload.synonym_hint,
                is_power=payload.is_power,
            )
            db.add(word)
            db.flush()
        if word.id not in seen_ids:
            seen_ids.add(word.id)
            result.append(word)

    return result


def _get_classroom_word_list(
    db: Session,
    classroom_id: int,
    word_list_id: int,
) -> WordList:
    """Busca una lista que pertenece explícitamente al aula indicada."""
    word_list = db.scalar(
        select(WordList).where(
            WordList.id == word_list_id,
            WordList.classroom_id == classroom_id,
        )
    )
    if word_list is None:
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



def _get_owned_classroom(
    db: Session,
    classroom_id: int,
    user: User,
) -> Classroom:
    """Devuelve un aula editable por el docente o por un administrador."""
    query = select(Classroom).where(Classroom.id == classroom_id)
    if role_value(user) != "admin":
        query = query.where(Classroom.teacher_id == user.id)
    classroom = db.scalar(query)
    if classroom is None:
        raise _not_found()
    return classroom


def _has_classroom_access(db: Session, classroom_id: int, user: User) -> bool:
    """Verifica alcance admin, propiedad docente o pertenencia estudiantil."""
    if role_value(user) == "admin":
        return db.scalar(select(Classroom.id).where(Classroom.id == classroom_id)) is not None
    if has_teacher_privileges(user):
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


def _to_summary(word_list: WordList) -> WordListSummary:
    """Convierte una lista ORM al resumen usado en catálogos y aulas."""
    return WordListSummary(
        id=word_list.id,
        name=word_list.name,
        description=word_list.description,
        classroom_id=word_list.classroom_id,
        teacher_id=word_list.teacher_id,
        created_at=word_list.created_at,
        word_count=len(word_list.words),
    )


def _to_response(word_list: WordList) -> WordListResponse:
    """Convierte la lista ORM y sus palabras al contrato público."""
    words = sorted(word_list.words, key=lambda word: word.id)
    return WordListResponse(
        id=word_list.id,
        name=word_list.name,
        description=word_list.description,
        classroom_id=word_list.classroom_id,
        teacher_id=word_list.teacher_id,
        created_at=word_list.created_at,
        words=[
            WordSummary(
                id=word.id,
                word=word.word,
                translation=word.translation,
                level=getattr(word.level, "value", word.level),
                theme=word.theme,
                definition_en=word.definition_en,
                synonym_hint=word.synonym_hint,
                is_power=word.is_power,
            )
            for word in words
        ],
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
    return _to_response(word_list)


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
    word_list = _get_classroom_word_list(db, classroom.id, word_list_id)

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
    if "word_ids" in provided or "words" in provided:
        word_list.words = _resolve_or_create_words(
            db,
            payload.word_ids or [],
            payload.words or [],
        )

    db.commit()
    db.refresh(word_list)
    return _to_response(word_list)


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
    word_list = _get_classroom_word_list(db, classroom.id, word_list_id)

    try:
        generated = generate_puzzle(word_list.words)
    except GridGenerationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    puzzle = Puzzle(
        title=_unique_puzzle_title(db, word_list, generated.level),
        theme=generated.theme,
        level=generated.level,
        rows=generated.rows,
        cols=generated.cols,
        classroom_id=classroom.id,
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
    return [_to_response(word_list) for word_list in word_lists]


@router.get("/word-lists", response_model=list[WordListSummary])
def list_available_word_lists(
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(require_teacher)],
) -> list[WordListSummary]:
    """Lista las listas del docente para asignarlas a sus aulas."""
    query = select(WordList)
    if role_value(current_user) != "admin":
        query = query.where(WordList.teacher_id == current_user.id)
    word_lists = db.scalars(query.order_by(WordList.id)).all()
    return [_to_summary(word_list) for word_list in word_lists]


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

    if role_value(current_user) == "admin":
        return _to_response(word_list)
    if has_teacher_privileges(current_user):
        if word_list.teacher_id != current_user.id:
            raise _not_found()
        return _to_response(word_list)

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

    return _to_response(word_list)
