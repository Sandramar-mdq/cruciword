from __future__ import annotations

from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

TelemetryEventType = Literal["app_open", "game_start", "game_complete", "game_abandon"]
MAX_EVENT_ID = 64
MAX_SESSION_ID = 64


def _clean_id(value: str, min_len: int = 8) -> str:
    cleaned = "".join(ch for ch in str(value).strip() if ch.isalnum() or ch in "-_")
    if len(cleaned) < min_len:
        raise ValueError("identificador invalido.")
    return cleaned[:MAX_EVENT_ID]


def _clean_optional(value: object, max_len: int) -> str | None:
    if value is None:
        return None
    cleaned = " ".join(str(value).split()).strip()
    if not cleaned:
        return None
    return cleaned[:max_len]


class TelemetryEventBase(BaseModel):
    model_config = ConfigDict(extra="ignore")

    event_id: str = Field(min_length=8, max_length=MAX_EVENT_ID)
    event_type: TelemetryEventType
    cefr_level: str | None = Field(default=None, max_length=8)
    pack_id: str | None = Field(default=None, max_length=64)
    duration_seconds: int | None = Field(default=None, ge=0, le=86400)
    words_solved: int | None = Field(default=None, ge=0, le=500)
    words_total: int | None = Field(default=None, ge=0, le=500)
    client_created_at: datetime | None = None

    @field_validator("event_id")
    @classmethod
    def clean_event_id(cls, value: str) -> str:
        return _clean_id(value)

    @field_validator("cefr_level", "pack_id", mode="before")
    @classmethod
    def clean_optional_text(cls, value: object, info) -> str | None:
        max_len = 8 if info.field_name == "cefr_level" else 64
        return _clean_optional(value, max_len)


class AnonTelemetryEventCreate(TelemetryEventBase):
    anon_session_id: str = Field(min_length=8, max_length=MAX_SESSION_ID)

    @field_validator("anon_session_id")
    @classmethod
    def clean_anon_session_id(cls, value: str) -> str:
        return _clean_id(value)


class AuthTelemetryEventCreate(TelemetryEventBase):
    classroom_id: int | None = Field(default=None, ge=1)


class TelemetryEventResponse(BaseModel):
    ok: bool = True
    stored: bool = True
    id: int | None = None
