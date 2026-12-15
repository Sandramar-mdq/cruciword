from __future__ import annotations

from datetime import datetime, timezone

from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.services.classroom_service import generate_join_code
from models import TeacherEnablementCode, User, UserRole

MAX_CODE_ATTEMPTS = 10
TEACHER_CODE_LENGTH = 8


def normalize_teacher_code(value: str) -> str:
    return value.strip().upper()


def code_status(code: TeacherEnablementCode) -> str:
    if code.revoked_at is not None:
        return "revoked"
    if code.redeemed_at is not None or code.redeemed_by_user_id is not None:
        return "redeemed"
    return "available"


def generate_teacher_code() -> str:
    # Reusa alfabeto seguro (sin I/O/0/1) para que sea fácil de copiar/dictar.
    return generate_join_code(TEACHER_CODE_LENGTH)


def create_teacher_code(db: Session, admin_user_id: int) -> TeacherEnablementCode:
    for _ in range(MAX_CODE_ATTEMPTS):
        candidate = generate_teacher_code()
        exists = db.scalar(select(TeacherEnablementCode.id).where(TeacherEnablementCode.code == candidate))
        if exists is not None:
            continue
        row = TeacherEnablementCode(code=candidate, created_by_admin_id=admin_user_id)
        db.add(row)
        try:
            db.commit()
        except IntegrityError:
            db.rollback()
            continue
        db.refresh(row)
        return row
    raise RuntimeError("No se pudo generar un código de habilitación único.")


def list_teacher_codes(db: Session, status: str | None = None) -> list[TeacherEnablementCode]:
    rows = db.scalars(select(TeacherEnablementCode).order_by(TeacherEnablementCode.created_at.desc(), TeacherEnablementCode.id.desc())).all()
    if not status:
        return rows
    wanted = status.strip().lower()
    return [row for row in rows if code_status(row) == wanted]


def revoke_teacher_code(db: Session, code_id: int) -> TeacherEnablementCode | None:
    row = db.get(TeacherEnablementCode, code_id)
    if row is None:
        return None
    if row.redeemed_at is not None or row.redeemed_by_user_id is not None:
        return row
    if row.revoked_at is None:
        row.revoked_at = datetime.now(timezone.utc)
        db.add(row)
        db.commit()
        db.refresh(row)
    return row


def redeem_teacher_code(db: Session, user: User, raw_code: str) -> tuple[TeacherEnablementCode, User, str]:
    code = normalize_teacher_code(raw_code)
    if not code:
        raise ValueError("Ingresa un código de habilitación.")
    row = db.scalar(select(TeacherEnablementCode).where(TeacherEnablementCode.code == code))
    if row is None:
        raise LookupError("Ese código no es válido. Revisa que está bien escrito.")
    if row.revoked_at is not None:
        raise PermissionError("Ese código ya no estádisponible. Pide uno nuevo a la persona administradora.")
    if row.redeemed_at is not None or row.redeemed_by_user_id is not None:
        raise PermissionError("Ese código ya fue usado. Si necesitas otro, pide uno nuevo a la persona administradora.")

    role = getattr(user.role, "value", user.role)
    if role == UserRole.TEACHER.value:
        return row, user, "Tu cuenta ya tiene acceso docente."
    if role != UserRole.STUDENT.value:
        raise PermissionError("Este código estápensado para cuentas de estudiante.")

    now = datetime.now(timezone.utc)
    row.redeemed_by_user_id = user.id
    row.redeemed_at = now
    user.role = UserRole.TEACHER
    db.add(row)
    db.add(user)
    db.commit()
    db.refresh(row)
    db.refresh(user)
    return row, user, "Listo. Tu cuenta ahora tiene acceso docente."
