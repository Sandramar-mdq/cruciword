from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.schemas.user import UserResponse

TeacherCodeStatus = Literal["available", "redeemed", "revoked"]


class TeacherCodeRedeemRequest(BaseModel):
    code: str = Field(min_length=4, max_length=32)

    @field_validator("code", mode="before")
    @classmethod
    def normalize_code(cls, value: object) -> object:
        if isinstance(value, str):
            return value.strip().upper()
        return value


class TeacherCodeResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    code: str
    status: TeacherCodeStatus
    created_by_admin_id: int
    redeemed_by_user_id: int | None
    created_at: datetime
    redeemed_at: datetime | None
    revoked_at: datetime | None


class TeacherCodeRedeemResponse(BaseModel):
    message: str
    user: UserResponse
    code: TeacherCodeResponse
