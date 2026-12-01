from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.user import UserRoleValue


class LoginRequest(BaseModel):
    """Credenciales de acceso; el rol se obtiene siempre de la base de datos."""

    username: str
    password: str = Field(min_length=6, max_length=128)


class Token(BaseModel):
    """Bearer token devuelto tras autenticación."""

    access_token: str
    token_type: str = "bearer"


class TokenPayload(BaseModel):
    """Datos mínimos extraídos del token."""

    sub: str | None = None
    role: UserRoleValue | None = None
