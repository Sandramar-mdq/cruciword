from __future__ import annotations

from pydantic import BaseModel, Field

from app.schemas.user import UserRoleValue


class AdminUserUpdate(BaseModel):
    username: str | None = None
    password: str | None = Field(default=None, min_length=6, max_length=128)
    role: UserRoleValue | None = None


class AdminMetricsResponse(BaseModel):
    total_users: int
    students: int
    teachers: int
    admins: int
    classrooms: int
    puzzles: int
    word_lists: int
    puzzle_completions: int
