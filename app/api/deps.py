from __future__ import annotations

from typing import Annotated, cast

from fastapi import Depends, HTTPException, status
from fastapi.security import OAuth2PasswordBearer
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.security import decode_access_token
from app.db.database import get_db
from app.schemas.user import UserResponse, UserRoleValue
from models import User, UserRole

oauth2_scheme = OAuth2PasswordBearer(tokenUrl="/api/auth/login")
oauth2_optional_scheme = OAuth2PasswordBearer(
    tokenUrl="/api/auth/login",
    auto_error=False,
)
TEACHER_ROLES: frozenset[str] = frozenset(
    {UserRole.TEACHER.value, UserRole.ADMIN.value}
)


def role_value(user: User) -> UserRoleValue:
    """Devuelve el rol del usuario como valor de contrato, enum o str."""
    value = getattr(user.role, "value", user.role)
    return cast(UserRoleValue, value)


def has_teacher_privileges(user: User) -> bool:
    """Indica si el usuario tiene permisos docentes, incluidos los administradores."""
    return role_value(user) in TEACHER_ROLES


def to_user_response(user: User) -> UserResponse:
    """Convierte el ORM a respuesta pública sin exponer el hash."""
    return UserResponse(
        id=user.id,
        username=user.email,
        role=role_value(user),
        created_at=user.created_at,
    )


def get_current_user(
    token: Annotated[str, Depends(oauth2_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> User:
    """Devuelve el usuario autenticado a partir del JWT."""
    credentials_error = HTTPException(
        status_code=status.HTTP_401_UNAUTHORIZED,
        detail="Credenciales de autenticación inválidas.",
        headers={"WWW-Authenticate": "Bearer"},
    )

    try:
        payload = decode_access_token(token)
    except ValueError as exc:
        raise credentials_error from exc

    if not payload.sub:
        raise credentials_error

    user = db.scalar(select(User).where(User.email == payload.sub))
    if user is None:
        raise credentials_error

    return user


def get_current_active_user(
    current_user: Annotated[User, Depends(get_current_user)],
) -> User:
    """Devuelve el usuario autenticado; punto de extensión para estados futuros."""
    return current_user


def get_optional_current_user(
    token: Annotated[str | None, Depends(oauth2_optional_scheme)],
    db: Annotated[Session, Depends(get_db)],
) -> User | None:
    """Devuelve el usuario si hay sesión válida; si no, continúa como invitado."""
    if not token:
        return None
    try:
        payload = decode_access_token(token)
    except ValueError:
        return None
    if not payload.sub:
        return None
    return db.scalar(select(User).where(User.email == payload.sub))


def get_current_teacher_user(
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> User:
    """Permite el acceso solo a usuarios con rol docente."""
    if role_value(current_user) != UserRole.TEACHER.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Esta acción requiere un rol de profesor.",
        )
    return current_user


def require_student(
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> User:
    """Permite el acceso solo a cuentas de estudiante."""
    if role_value(current_user) != UserRole.STUDENT.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Esta acción está disponible para cuentas de estudiante.",
        )
    return current_user


def require_admin(
    current_user: Annotated[User, Depends(get_current_active_user)],
) -> User:
    """Permite el acceso solo a usuarios con rol de administrador."""
    if role_value(current_user) != UserRole.ADMIN.value:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Esta acción requiere un rol de administrador.",
        )
    return current_user


require_teacher = get_current_teacher_user
