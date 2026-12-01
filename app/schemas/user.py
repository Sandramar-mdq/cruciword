from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

UserRoleValue = Literal["student", "teacher", "admin"]
PublicRegisterRole = Literal["student"]


class UserCreate(BaseModel):
    """Registro público; siempre crea una cuenta de estudiante."""

    username: str
    password: str = Field(min_length=6, max_length=128)
    role: PublicRegisterRole = "student"


class AdminUserCreate(BaseModel):
    """Alta de usuarios realizada por un administrador."""

    username: str
    password: str = Field(min_length=6, max_length=128)
    role: UserRoleValue = "student"


class UserResponse(BaseModel):
    """Datos públicos del usuario; nunca expone el hash."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    role: UserRoleValue
    created_at: datetime
