from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.deps import (
    get_current_active_user,
    has_teacher_privileges,
    role_value,
)
from app.db.database import get_db
from app.schemas.telemetry import (
    AnonTelemetryEventCreate,
    AuthTelemetryEventCreate,
    TelemetryEventResponse,
)
from models import (
    AnonTelemetryEvent,
    AuthTelemetryEvent,
    Classroom,
    User,
    student_classrooms,
)

router = APIRouter()


def _enrolled_count(db: Session, user_id: int) -> int:
    return int(
        db.scalar(
            select(func.count()).select_from(student_classrooms).where(student_classrooms.c.student_id == user_id)
        )
        or 0
    )


def _auth_context(db: Session, user: User) -> tuple[str, int]:
    role = role_value(user)
    enrolled = _enrolled_count(db, user.id)
    if role == "student":
        context = "classroom_student" if enrolled > 0 else "independent"
    elif role == "teacher":
        context = "teacher"
    elif role == "admin":
        context = "admin"
    else:
        context = "independent"
    return context, enrolled


def _valid_classroom_id(db: Session, user: User, classroom_id: int | None) -> int | None:
    """Conserva el aula solo si existe y el usuario tiene acceso a ella."""
    if classroom_id is None:
        return None
    if role_value(user) == "admin":
        exists = db.scalar(select(Classroom.id).where(Classroom.id == classroom_id))
        return classroom_id if exists is not None else None
    if has_teacher_privileges(user):
        exists = db.scalar(
            select(Classroom.id).where(
                Classroom.id == classroom_id,
                Classroom.teacher_id == user.id,
            )
        )
        return classroom_id if exists is not None else None
    enrolled = db.scalar(
        select(student_classrooms.c.student_id).where(
            student_classrooms.c.classroom_id == classroom_id,
            student_classrooms.c.student_id == user.id,
        )
    )
    return classroom_id if enrolled is not None else None


@router.post("/telemetry/anon", response_model=TelemetryEventResponse, status_code=status.HTTP_200_OK)
def track_anon_telemetry(
    payload: AnonTelemetryEventCreate,
    db: Annotated[Session, Depends(get_db)],
) -> TelemetryEventResponse:
    existing = db.scalar(select(AnonTelemetryEvent).where(AnonTelemetryEvent.event_id == payload.event_id))
    if existing is not None:
        return TelemetryEventResponse(ok=True, stored=False, id=existing.id)

    row = AnonTelemetryEvent(
        event_id=payload.event_id,
        anon_session_id=payload.anon_session_id,
        event_type=payload.event_type,
        cefr_level=payload.cefr_level,
        pack_id=payload.pack_id,
        duration_seconds=payload.duration_seconds,
        words_solved=payload.words_solved,
        words_total=payload.words_total,
        client_created_at=payload.client_created_at,
    )
    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(AnonTelemetryEvent).where(AnonTelemetryEvent.event_id == payload.event_id))
        if existing is None:
            raise
        return TelemetryEventResponse(ok=True, stored=False, id=existing.id)
    db.refresh(row)
    return TelemetryEventResponse(ok=True, stored=True, id=row.id)


@router.post("/telemetry/auth", response_model=TelemetryEventResponse, status_code=status.HTTP_200_OK)
def track_auth_telemetry(
    payload: AuthTelemetryEventCreate,
    db: Annotated[Session, Depends(get_db)],
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> TelemetryEventResponse:
    existing = db.scalar(select(AuthTelemetryEvent).where(AuthTelemetryEvent.event_id == payload.event_id))
    if existing is not None:
        return TelemetryEventResponse(ok=True, stored=False, id=existing.id)

    user_context, enrolled_count = _auth_context(db, current_user)
    classroom_id = _valid_classroom_id(db, current_user, payload.classroom_id)
    row = AuthTelemetryEvent(
        event_id=payload.event_id,
        user_id=current_user.id,
        user_role=role_value(current_user),
        user_context=user_context,
        classroom_id=classroom_id,
        enrolled_classrooms_count=enrolled_count,
        event_type=payload.event_type,
        cefr_level=payload.cefr_level,
        pack_id=payload.pack_id,
        duration_seconds=payload.duration_seconds,
        words_solved=payload.words_solved,
        words_total=payload.words_total,
        client_created_at=payload.client_created_at,
    )
    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(select(AuthTelemetryEvent).where(AuthTelemetryEvent.event_id == payload.event_id))
        if existing is not None:
            return TelemetryEventResponse(ok=True, stored=False, id=existing.id)
        if classroom_id is not None:
            row = AuthTelemetryEvent(
                event_id=payload.event_id,
                user_id=current_user.id,
                user_role=role_value(current_user),
                user_context=user_context,
                classroom_id=None,
                enrolled_classrooms_count=enrolled_count,
                event_type=payload.event_type,
                cefr_level=payload.cefr_level,
                pack_id=payload.pack_id,
                duration_seconds=payload.duration_seconds,
                words_solved=payload.words_solved,
                words_total=payload.words_total,
                client_created_at=payload.client_created_at,
            )
            db.add(row)
            db.commit()
            db.refresh(row)
            return TelemetryEventResponse(ok=True, stored=True, id=row.id)
        raise
    db.refresh(row)
    return TelemetryEventResponse(ok=True, stored=True, id=row.id)
