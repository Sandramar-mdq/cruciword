from __future__ import annotations

import csv
import io
import os
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import Response
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.db.database import get_db
from models import AnonTelemetryEvent, AuthTelemetryEvent

router = APIRouter()

NO_STORE_HEADERS = {"Cache-Control": "no-store"}


def _expected_key() -> str:
    return (os.getenv("ADMIN_FEEDBACK_KEY") or "").strip()


def _require_key(provided: str | None) -> None:
    expected = _expected_key()
    if not expected or not provided or provided.strip() != expected:
        raise HTTPException(status_code=404, detail="No encontrado.")


def _csv_response(filename: str, headers: list[str], rows: list[list[object]]) -> Response:
    buffer = io.StringIO()
    writer = csv.writer(buffer, lineterminator="\n")
    writer.writerow(headers)
    for row in rows:
        writer.writerow(["" if value is None else value for value in row])
    return Response(
        content=buffer.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={**NO_STORE_HEADERS, "Content-Disposition": f'attachment; filename="{filename}"'},
    )


@router.get("/telemetry/anon.csv", include_in_schema=False)
def export_anon_telemetry_csv(
    db: Annotated[Session, Depends(get_db)],
    key: str | None = Query(default=None),
    x_admin_key: str | None = Header(default=None, alias="X-Admin-Key"),
) -> Response:
    _require_key(x_admin_key or key)
    rows = db.scalars(select(AnonTelemetryEvent).order_by(AnonTelemetryEvent.created_at.desc(), AnonTelemetryEvent.id.desc())).all()
    data = [
        [
            row.id,
            row.event_id,
            row.anon_session_id,
            row.event_type,
            row.cefr_level,
            row.pack_id,
            row.duration_seconds,
            row.words_solved,
            row.words_total,
            row.client_created_at.isoformat() if row.client_created_at else None,
            row.created_at.isoformat() if row.created_at else None,
        ]
        for row in rows
    ]
    return _csv_response(
        "anon_telemetry_events.csv",
        [
            "id",
            "event_id",
            "anon_session_id",
            "event_type",
            "cefr_level",
            "pack_id",
            "duration_seconds",
            "words_solved",
            "words_total",
            "client_created_at",
            "created_at",
        ],
        data,
    )


@router.get("/telemetry/auth.csv", include_in_schema=False)
def export_auth_telemetry_csv(
    db: Annotated[Session, Depends(get_db)],
    key: str | None = Query(default=None),
    x_admin_key: str | None = Header(default=None, alias="X-Admin-Key"),
) -> Response:
    _require_key(x_admin_key or key)
    rows = db.scalars(select(AuthTelemetryEvent).order_by(AuthTelemetryEvent.created_at.desc(), AuthTelemetryEvent.id.desc())).all()
    data = [
        [
            row.id,
            row.event_id,
            row.user_id,
            row.user_role,
            row.user_context,
            row.classroom_id,
            row.enrolled_classrooms_count,
            row.event_type,
            row.cefr_level,
            row.pack_id,
            row.duration_seconds,
            row.words_solved,
            row.words_total,
            row.client_created_at.isoformat() if row.client_created_at else None,
            row.created_at.isoformat() if row.created_at else None,
        ]
        for row in rows
    ]
    return _csv_response(
        "auth_telemetry_events.csv",
        [
            "id",
            "event_id",
            "user_id",
            "user_role",
            "user_context",
            "classroom_id",
            "enrolled_classrooms_count",
            "event_type",
            "cefr_level",
            "pack_id",
            "duration_seconds",
            "words_solved",
            "words_total",
            "client_created_at",
            "created_at",
        ],
        data,
    )
