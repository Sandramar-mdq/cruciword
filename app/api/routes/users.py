from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy import delete
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_student, role_value, to_user_response
from app.db.database import get_db
from app.schemas.teacher_code import (
    TeacherCodeRedeemRequest,
    TeacherCodeRedeemResponse,
    TeacherCodeResponse,
)
from app.schemas.user import UserResponse
from app.services.teacher_code_service import code_status, redeem_teacher_code
from models import (
    AuthTelemetryEvent,
    User,
    UserPracticeState,
    UserProgress,
    student_classrooms,
)

router = APIRouter()


@router.get("/me", response_model=UserResponse)
def read_current_user(
    current_user: Annotated[User, Depends(get_current_user)],
) -> UserResponse:
    """Devuelve los datos públicos del usuario autenticado."""
    return to_user_response(current_user)


@router.post("/me/teacher-code/redeem", response_model=TeacherCodeRedeemResponse)
def redeem_teacher_enablement_code(
    payload: TeacherCodeRedeemRequest,
    current_user: Annotated[User, Depends(get_current_user)],
    db: Annotated[Session, Depends(get_db)],
) -> TeacherCodeRedeemResponse:
    """Canjea un código de habilitación docente para una cuenta de estudiante."""
    if role_value(current_user) != "student":
        # Mensaje calmo para roles no elegibles.
        if role_value(current_user) == "teacher":
            raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail="Tu cuenta ya tiene acceso docente.")
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Este código estápensado para cuentas de estudiante.",
        )
    try:
        row, user, message = redeem_teacher_code(db, current_user, payload.code)
    except ValueError as exc:
        raise HTTPException(status_code=status.HTTP_422_UNPROCESSABLE_ENTITY, detail=str(exc)) from exc
    except LookupError as exc:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail=str(exc)) from exc
    except PermissionError as exc:
        raise HTTPException(status_code=status.HTTP_409_CONFLICT, detail=str(exc)) from exc

    return TeacherCodeRedeemResponse(
        message=message,
        user=to_user_response(user),
        code=TeacherCodeResponse(
            id=row.id,
            code=row.code,
            status=code_status(row),  # type: ignore[arg-type]
            created_by_admin_id=row.created_by_admin_id,
            redeemed_by_user_id=row.redeemed_by_user_id,
            created_at=row.created_at,
            redeemed_at=row.redeemed_at,
            revoked_at=row.revoked_at,
        ),
    )


@router.delete("/me", response_class=Response, status_code=status.HTTP_204_NO_CONTENT)
def delete_current_user(
    current_user: Annotated[User, Depends(require_student)],
    db: Annotated[Session, Depends(get_db)],
) -> Response:
    """Elimina la cuenta propia de estudiante y sus datos asociados."""
    user_id = current_user.id
    db.execute(delete(student_classrooms).where(student_classrooms.c.student_id == user_id))
    db.execute(delete(UserProgress).where(UserProgress.user_id == user_id))
    db.execute(delete(UserPracticeState).where(UserPracticeState.user_id == user_id))
    db.execute(delete(AuthTelemetryEvent).where(AuthTelemetryEvent.user_id == user_id))
    # Los códigos canjeados conservan el historial y se desvinculan por FK SET NULL.
    user = db.get(User, user_id)
    if user is not None:
        db.delete(user)
    db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)
