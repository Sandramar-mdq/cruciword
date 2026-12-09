from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field, field_validator

MAX_SUGGESTION_LEN = 280


class PackFeedbackCreate(BaseModel):
    client_event_id: str = Field(min_length=8, max_length=64)
    needs_more_content: bool
    suggestion_text: str | None = Field(default=None, max_length=MAX_SUGGESTION_LEN)
    cefr_level: str | None = Field(default=None, max_length=8)
    pack_id: str | None = Field(default=None, max_length=64)

    @field_validator("client_event_id")
    @classmethod
    def clean_client_event_id(cls, value: str) -> str:
        cleaned = "".join(ch for ch in value.strip() if ch.isalnum() or ch in "-_")
        if len(cleaned) < 8:
            raise ValueError("client_event_id invalido.")
        return cleaned[:64]

    @field_validator("suggestion_text")
    @classmethod
    def clean_suggestion(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(str(value).replace("\x00", " ").split()).strip()
        if not cleaned:
            return None
        return cleaned[:MAX_SUGGESTION_LEN]

    @field_validator("cefr_level", "pack_id", mode="before")
    @classmethod
    def clean_optional(cls, value: object) -> str | None:
        if value is None:
            return None
        cleaned = " ".join(str(value).split()).strip()
        return cleaned or None


class PackFeedbackResponse(BaseModel):
    ok: bool = True
    stored: bool = True
    id: int | None = None
    created_at: datetime | None = None
