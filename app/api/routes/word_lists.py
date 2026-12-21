from __future__ import annotations

import re
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import select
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
    word_list_words,
)

router = APIRouter()

GLOBAL_MAX_WORDS = 5
GLOBAL_LIST_TITLE_PATTERN = re.compile(r"\(lista\s+\d+\)(?:\s*#\d+)?\s*$")


def is_stale_global_list_puzzle(puzzle: Puzzle) -> bool:
    """Detecta crucigramas públicos de lista global con más de 5 palabras."""
    title = (puzzle.title or "").strip()
    return (
        puzzle.classroom_id is None
        and GLOBAL_LIST_TITLE_PATTERN.search(title) is not None
        and len(puzzle.puzzle_words) > GLOBAL_MAX_WORDS
    )


def _generation_words(word_list: WordList) -> list[Word]:
    words = list(word_list.words or [])
    if word_list.classroom_id is None:
        return words[:GLOBAL_MAX_WORDS]
    return words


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


def _word_is_shared(db: Session, word: Word) -> bool:
    """Evita mutar un Word ya usado por listas/puzzles (compartido)."""
    used_in_list = db.scalar(select(word_list_words.c.word_id).where(word_list_words.c.word_id == word.id).limit(1))
    if used_in_list is not None:
        return True
    used_in_puzzle = db.scalar(select(PuzzleWord.id).where(PuzzleWord.word_id == word.id).limit(1))
    return used_in_puzzle is not None


def _resolve_or_create_words(
    db: Session,
    word_ids: list[int],
    word_inputs: list[WordInput],
) -> list[Word]:
    """Combina palabras del banco con nuevas palabras; no muta Words compartidos."""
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
                example=payload.example,
                is_power=payload.is_power,
            )
            db.add(word)
            db.flush()
        else:
            word.translation = payload.translation
            word.theme = payload.theme
            word.definition_en = payload.definition_en
            word.synonym_hint = payload.synonym_hint
            word.example = payload.example
            word.is_power = payload.is_power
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


def _list_title_pattern(word_list_id: int) -> re.Pattern[str]:
    return re.compile(rf"\(lista\s+{word_list_id}\)(?:\s*#\d+)?\s*$", re.IGNORECASE)


def _puzzles_for_word_list(
    db: Session, word_list: WordList
) -> list[Puzzle]:
    """Localiza puzzles ligados a una lista por convención de título + scope."""
    pattern = _list_title_pattern(word_list.id)
    query = select(Puzzle).where(Puzzle.classroom_id == word_list.classroom_id)
    puzzles = db.scalars(query.order_by(Puzzle.id)).all()
    return [puzzle for puzzle in puzzles if pattern.search((puzzle.title or "").strip())]


def _sync_puzzles_for_word_list(db: Session, word_list: WordList) -> None:
    """Regenera o invalida snapshots puzzle_words cuando cambia la lista."""
    puzzles = _puzzles_for_word_list(db, word_list)
    if not puzzles:
        return
    try:
        generated = generate_puzzle(_generation_words(word_list))
    except GridGenerationError:
        generated = None

    for puzzle in puzzles:
        # Reemplazo explícito para evitar conflictos de unicidad en la sesión.
        db.query(PuzzleWord).filter(PuzzleWord.puzzle_id == puzzle.id).delete(
            synchronize_session=False
        )
        puzzle.puzzle_words.clear()
        db.flush()
        if generated is None:
            continue
        puzzle.theme = generated.theme
        puzzle.level = generated.level
        puzzle.rows = generated.rows
        puzzle.cols = generated.cols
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


def _delete_puzzles_for_word_list(db: Session, word_list: WordList) -> int:
    puzzles = _puzzles_for_word_list(db, word_list)
    for puzzle in puzzles:
        db.delete(puzzle)  # cascade elimina puzzle_words (y progreso asociado)
    return len(puzzles)


def _create_puzzle_from_word_list(
    db: Session,
    word_list: WordList,
    *,
    reuse_existing: bool = False,
) -> PuzzleDetailResponse:
    """Crea un crucigrama local a partir de una lista del banco propio."""
    try:
        generated = generate_puzzle(_generation_words(word_list))
    except GridGenerationError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc

    _sync_puzzles_for_word_list(db, word_list)
    if reuse_existing:
        reusable = [
            puzzle
            for puzzle in _puzzles_for_word_list(db, word_list)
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
        classroom_id=word_list.classroom_id,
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
                example=word.example,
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
    words_changed = "word_ids" in provided or "words" in provided
    if words_changed:
        word_list.words = _resolve_or_create_words(
            db,
            payload.word_ids or [],
            payload.words or [],
        )
        # Hook: evita snapshots stale en puzzles generados desde esta lista.
        _sync_puzzles_for_word_list(db, word_list)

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

    return _create_puzzle_from_word_list(db, word_list)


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
    word_lists = db.scalars(
        select(WordList)
        .where(WordList.teacher_id == current_user.id)
        .order_by(WordList.id)
    ).all()
    return [_to_summary(word_list) for word_list in word_lists]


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
    return [_to_summary(row) for row in rows]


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
