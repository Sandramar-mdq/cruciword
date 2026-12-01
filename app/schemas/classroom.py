from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

ClassroomStatusValue = Literal["active", "archived"]


class ClassroomCreate(BaseModel):
    """Datos para crear un aula docente."""

    name: str = Field(min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)


class ClassroomUpdate(BaseModel):
    """Cambios opcionales del aula; permite archivar y rotar el código."""

    name: str | None = Field(default=None, min_length=1, max_length=120)
    description: str | None = Field(default=None, max_length=500)
    status: ClassroomStatusValue | None = None
    regenerate_code: bool = False


class ClassroomResponse(BaseModel):
    """Aula visible por docentes y estudiantes vinculados."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    description: str | None
    join_code: str
    teacher_id: int
    status: ClassroomStatusValue
    student_count: int
    created_at: datetime
    updated_at: datetime


class ClassroomStudentResponse(BaseModel):
    """Matriculado básico mostrado en el detalle del aula."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    joined_at: datetime


class ClassroomDetailResponse(ClassroomResponse):
    """Detalle del aula con el listado básico de matriculados."""

    students: list[ClassroomStudentResponse]


class ClassroomProgressResponse(BaseModel):
    """Agregados no punitivos del avance de un aula."""

    classroom_id: int
    students_enrolled: int
    students_with_progress: int
    puzzles_available: int
    puzzles_completed: int
    completion_percent: float = Field(ge=0, le=100)
    average_best_score: float
    retention_completed: int
    average_retention_score: float
    word_lists_assigned: int
    last_activity_at: datetime | None
    generated_at: datetime


class ClassroomJoin(BaseModel):
    """Código de clase normalizado antes de validarse."""

    join_code: str

    @field_validator("join_code", mode="before")
    @classmethod
    def normalize_join_code(cls, value: object) -> object:
        """Elimina espacios y convierte el código a mayúsculas."""
        if isinstance(value, str):
            return value.strip().upper()
        return value
