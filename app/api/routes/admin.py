from __future__ import annotations

import re
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from app.api.deps import require_admin, to_user_response
from app.api.routes.word_lists import GLOBAL_MAX_WORDS
from app.core.security import hash_password
from app.db.database import get_db
from app.schemas.admin import AdminMetricsResponse, AdminUserUpdate
from app.schemas.teacher_code import TeacherCodeResponse
from app.schemas.user import AdminUserCreate, UserResponse
from app.schemas.word_list import (
    AdminWordListCreate,
    AdminWordListUpdate,
    WordListResponse,
    WordListSummary,
    WordSummary,
)
from app.services.grid_generator import GridGenerationError, generate_puzzle
from app.services.teacher_code_service import (
    code_status,
    create_teacher_code,
    list_teacher_codes,
    revoke_teacher_code,
)
from models import (
    Classroom,
    Level,
    Puzzle,
    PuzzleDirection,
    PuzzleWord,
    TeacherEnablementCode,
    User,
    UserPracticeState,
    UserProgress,
    Word,
    WordList,
    classroom_word_lists,
    student_classrooms,
)

router = APIRouter()


def _user_or_404(db: Session, user_id: int) -> User:
    user = db.get(User, user_id)
    if user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Usuario no encontrado.")
    return user


def _word_list_or_404(db: Session, word_list_id: int) -> WordList:
    word_list = db.get(WordList, word_list_id)
    if word_list is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Lista no encontrada.")
    return word_list


def _word_summary(word: Word) -> WordSummary:
    return WordSummary(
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


def _word_list_summary(word_list: WordList) -> WordListSummary:
    return WordListSummary(
        id=word_list.id,
        name=word_list.name,
        description=word_list.description,
        classroom_id=word_list.classroom_id,
        teacher_id=word_list.teacher_id,
        created_at=word_list.created_at,
        word_count=len(word_list.words),
    )


def _word_list_response(word_list: WordList) -> WordListResponse:
    return WordListResponse(
        id=word_list.id,
        name=word_list.name,
        description=word_list.description,
        classroom_id=word_list.classroom_id,
        teacher_id=word_list.teacher_id,
        created_at=word_list.created_at,
        words=sorted([_word_summary(word) for word in word_list.words], key=lambda item: item.id),
    )


def _teacher_code_response(row: TeacherEnablementCode) -> TeacherCodeResponse:
    return TeacherCodeResponse(
        id=row.id,
        code=row.code,
        status=code_status(row),  # type: ignore[arg-type]
        created_by_admin_id=row.created_by_admin_id,
        redeemed_by_user_id=row.redeemed_by_user_id,
        created_at=row.created_at,
        redeemed_at=row.redeemed_at,
        revoked_at=row.revoked_at,
    )


def _resolve_or_create_words(db: Session, word_ids: list[int], word_inputs: list) -> list[Word]:
    """Resuelve/crea palabras sin mutar Words compartidos."""
    resolved: list[Word] = []
    seen: set[int] = set()
    if word_ids:
        found = {word.id: word for word in db.scalars(select(Word).where(Word.id.in_(word_ids))).all()}
        missing = [word_id for word_id in word_ids if word_id not in found]
        if missing:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=f"Palabras no encontradas: {missing}.")
        for word_id in word_ids:
            word = found[word_id]
            if word.id not in seen:
                seen.add(word.id)
                resolved.append(word)
    for payload in word_inputs:
        level = Level(payload.level)
        word = db.scalar(select(Word).where(Word.word == payload.word, Word.level == level))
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
        if word.id not in seen:
            seen.add(word.id)
            resolved.append(word)
    return resolved


def _list_title_pattern(word_list_id: int) -> re.Pattern[str]:
    return re.compile(rf"\(lista\s+{word_list_id}\)(?:\s*#\d+)?\s*$", re.IGNORECASE)


def _sync_global_puzzles_for_word_list(db: Session, word_list: WordList) -> None:
    """Hook global: regenera o limpia snapshots stale de puzzles de lista global."""
    pattern = _list_title_pattern(word_list.id)
    puzzles = db.scalars(
        select(Puzzle).where(Puzzle.classroom_id.is_(None)).order_by(Puzzle.id)
    ).all()
    puzzles = [p for p in puzzles if pattern.search((p.title or "").strip())]
    if not puzzles:
        return
    try:
        generated = generate_puzzle(
            list(word_list.words or [])[:GLOBAL_MAX_WORDS]
        )
    except GridGenerationError:
        generated = None
    for puzzle in puzzles:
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
            puzzle.puzzle_words.append(
                PuzzleWord(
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


@router.post("/users", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
def create_user(
    payload: AdminUserCreate,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(require_admin)],
) -> UserResponse:
    """Crea una cuenta con rol controlado, exclusivamente para administradores."""
    existing = db.scalar(select(User).where(User.email == payload.username))
    if existing is not None:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Ya existe una cuenta con ese usuario o email.")
    user = User(email=payload.username, hashed_password=hash_password(payload.password), role=payload.role)
    db.add(user)
    db.commit()
    db.refresh(user)
    return to_user_response(user)


@router.get("/users", response_model=list[UserResponse])
def list_users(
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(require_admin)],
    role: str | None = Query(default=None),
    q: str | None = Query(default=None),
) -> list[UserResponse]:
    """Lista usuarios para administración, con filtro opcional por rol o búsqueda."""
    query = select(User)
    if role:
        query = query.where(User.role == role)
    if q:
        term = f"%{q.strip().lower()}%"
        query = query.where(func.lower(User.email).like(term))
    users = db.scalars(query.order_by(User.created_at.desc(), User.id.desc())).all()
    return [to_user_response(user) for user in users]


@router.get("/users/{user_id}", response_model=UserResponse)
def get_user(
    user_id: int,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(require_admin)],
) -> UserResponse:
    return to_user_response(_user_or_404(db, user_id))


@router.patch("/users/{user_id}", response_model=UserResponse)
def update_user(
    user_id: int,
    payload: AdminUserUpdate,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(require_admin)],
) -> UserResponse:
    """Edita datos básicos de un usuario desde administración."""
    user = _user_or_404(db, user_id)
    if "username" in payload.model_fields_set and payload.username is not None:
        existing = db.scalar(select(User).where(User.email == payload.username, User.id != user.id))
        if existing is not None:
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Ya existe una cuenta con ese usuario o email.")
        user.email = payload.username
    if "role" in payload.model_fields_set and payload.role is not None:
        if user.id == admin.id and payload.role != "admin":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="No puedes quitarte tu propio rol de administración.")
        user.role = payload.role
    if "password" in payload.model_fields_set and payload.password is not None:
        user.hashed_password = hash_password(payload.password)
    db.add(user)
    db.commit()
    db.refresh(user)
    return to_user_response(user)


@router.delete("/users/{user_id}", response_class=Response, status_code=status.HTTP_204_NO_CONTENT)
def delete_user(
    user_id: int,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(require_admin)],
) -> Response:
    """Da de baja una cuenta de usuario desde administración."""
    user = _user_or_404(db, user_id)
    if user.id == admin.id:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="No puedes eliminar tu propia cuenta de administración desde aquí.")
    # Limpieza defensiva de asociaciones que pueden no tener cascade en todas las BD.
    db.execute(delete(student_classrooms).where(student_classrooms.c.student_id == user.id))
    db.execute(delete(UserProgress).where(UserProgress.user_id == user.id))
    db.execute(delete(UserPracticeState).where(UserPracticeState.user_id == user.id))
    db.delete(user)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/teacher-codes", response_model=TeacherCodeResponse, status_code=status.HTTP_201_CREATED)
def create_teacher_enablement_code(
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(require_admin)],
) -> TeacherCodeResponse:
    try:
        row = create_teacher_code(db, admin.id)
    except RuntimeError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc
    return _teacher_code_response(row)


@router.get("/teacher-codes", response_model=list[TeacherCodeResponse])
def get_teacher_enablement_codes(
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(require_admin)],
    status_filter: str | None = Query(default=None, alias="status"),
) -> list[TeacherCodeResponse]:
    return [_teacher_code_response(row) for row in list_teacher_codes(db, status_filter)]


@router.post("/teacher-codes/{code_id}/revoke", response_model=TeacherCodeResponse)
def revoke_teacher_enablement_code(
    code_id: int,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(require_admin)],
) -> TeacherCodeResponse:
    row = revoke_teacher_code(db, code_id)
    if row is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Código no encontrado.")
    return _teacher_code_response(row)


@router.get("/word-lists", response_model=list[WordListSummary])
def list_global_word_lists(
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(require_admin)],
) -> list[WordListSummary]:
    """Lista listas globales de vocabulario (no asociadas a un aula)."""
    rows = db.scalars(select(WordList).where(WordList.classroom_id.is_(None)).order_by(WordList.id.desc())).all()
    return [_word_list_summary(row) for row in rows]


@router.post("/word-lists", response_model=WordListResponse, status_code=status.HTTP_201_CREATED)
def create_global_word_list(
    payload: AdminWordListCreate,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(require_admin)],
) -> WordListResponse:
    word_list = WordList(name=payload.name, description=payload.description, teacher_id=admin.id, classroom_id=None)
    word_list.words = _resolve_or_create_words(db, payload.word_ids, payload.words)
    db.add(word_list)
    db.commit()
    db.refresh(word_list)
    return _word_list_response(word_list)


@router.get("/word-lists/{word_list_id}", response_model=WordListResponse)
def get_global_word_list(
    word_list_id: int,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(require_admin)],
) -> WordListResponse:
    row = _word_list_or_404(db, word_list_id)
    return _word_list_response(row)


@router.patch("/word-lists/{word_list_id}", response_model=WordListResponse)
def update_global_word_list(
    word_list_id: int,
    payload: AdminWordListUpdate,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(require_admin)],
) -> WordListResponse:
    row = _word_list_or_404(db, word_list_id)
    fields = payload.model_fields_set
    if "name" in fields and payload.name is not None:
        row.name = payload.name
    if "description" in fields:
        row.description = payload.description
    words_changed = "word_ids" in fields or "words" in fields
    if words_changed:
        row.words = _resolve_or_create_words(db, payload.word_ids or [], payload.words or [])
        _sync_global_puzzles_for_word_list(db, row)
    db.add(row)
    db.commit()
    db.refresh(row)
    return _word_list_response(row)


@router.delete("/word-lists/{word_list_id}", response_class=Response, status_code=status.HTTP_204_NO_CONTENT)
def delete_global_word_list(
    word_list_id: int,
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(require_admin)],
) -> Response:
    row = _word_list_or_404(db, word_list_id)
    # Hook: invalida puzzles globales ligados por convención antes de borrar la lista.
    _sync_global_puzzles_for_word_list(db, row)
    db.execute(delete(classroom_word_lists).where(classroom_word_lists.c.word_list_id == row.id))
    db.delete(row)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/metrics", response_model=AdminMetricsResponse)
def get_admin_metrics(
    db: Annotated[Session, Depends(get_db)],
    admin: Annotated[User, Depends(require_admin)],
) -> AdminMetricsResponse:
    """Métricas globales básicas para administración."""
    total_users = int(db.scalar(select(func.count()).select_from(User)) or 0)
    students = int(db.scalar(select(func.count()).select_from(User).where(User.role == "student")) or 0)
    teachers = int(db.scalar(select(func.count()).select_from(User).where(User.role == "teacher")) or 0)
    admins = int(db.scalar(select(func.count()).select_from(User).where(User.role == "admin")) or 0)
    classrooms = int(db.scalar(select(func.count()).select_from(Classroom)) or 0)
    puzzles = int(db.scalar(select(func.count()).select_from(Puzzle)) or 0)
    word_lists = int(db.scalar(select(func.count()).select_from(WordList)) or 0)
    completions = int(db.scalar(select(func.count()).select_from(UserProgress).where(UserProgress.is_completed.is_(True))) or 0)
    return AdminMetricsResponse(
        total_users=total_users,
        students=students,
        teachers=teachers,
        admins=admins,
        classrooms=classrooms,
        puzzles=puzzles,
        word_lists=word_lists,
        puzzle_completions=completions,
    )
