from __future__ import annotations

from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy import select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.database import get_db
from app.schemas.feedback import PackFeedbackCreate, PackFeedbackResponse
from models import PackFeedback

router = APIRouter()


@router.post("/feedback", response_model=PackFeedbackResponse, status_code=status.HTTP_200_OK)
def submit_pack_feedback(
    payload: PackFeedbackCreate,
    db: Annotated[Session, Depends(get_db)],
) -> PackFeedbackResponse:
    existing = db.scalar(
        select(PackFeedback).where(PackFeedback.client_event_id == payload.client_event_id)
    )
    if existing is not None:
        return PackFeedbackResponse(ok=True, stored=False, id=existing.id, created_at=existing.created_at)

    row = PackFeedback(
        client_event_id=payload.client_event_id,
        needs_more_content=payload.needs_more_content,
        suggestion_text=payload.suggestion_text,
        cefr_level=payload.cefr_level,
        pack_id=payload.pack_id,
    )
    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = db.scalar(
            select(PackFeedback).where(PackFeedback.client_event_id == payload.client_event_id)
        )
        if existing is None:
            raise
        return PackFeedbackResponse(ok=True, stored=False, id=existing.id, created_at=existing.created_at)
    db.refresh(row)
    return PackFeedbackResponse(ok=True, stored=True, id=row.id, created_at=row.created_at)
