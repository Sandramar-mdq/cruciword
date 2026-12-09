from __future__ import annotations

import html
import os
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query
from fastapi.responses import HTMLResponse
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.db.database import get_db
from models import PackFeedback

router = APIRouter()

NO_STORE_HEADERS = {"Cache-Control": "no-store"}


def _expected_key() -> str:
    return (os.getenv("ADMIN_FEEDBACK_KEY") or "").strip()


def _require_feedback_key(provided: str | None) -> None:
    expected = _expected_key()
    if not expected or not provided or provided.strip() != expected:
        raise HTTPException(status_code=404, detail="No encontrado.")


def _mask_text(value: str | None) -> str:
    if not value:
        return ""
    return html.escape(value, quote=True)


@router.get("/pack-feedback", response_class=HTMLResponse, include_in_schema=False)
def pack_feedback_admin(
    db: Annotated[Session, Depends(get_db)],
    key: str | None = Query(default=None),
    x_admin_key: str | None = Header(default=None, alias="X-Admin-Key"),
) -> HTMLResponse:
    _require_feedback_key(x_admin_key or key)
    total = int(db.scalar(select(func.count()).select_from(PackFeedback)) or 0)
    yes_count = int(
        db.scalar(
            select(func.count()).select_from(PackFeedback).where(PackFeedback.needs_more_content.is_(True))
        )
        or 0
    )
    no_count = total - yes_count
    rows = db.scalars(
        select(PackFeedback).order_by(PackFeedback.created_at.desc(), PackFeedback.id.desc()).limit(200)
    ).all()

    body_rows = []
    for row in rows:
        created = row.created_at.isoformat() if row.created_at else ""
        body_rows.append(
            "<tr>"
            f"<td>{_mask_text(created)}</td>"
            f"<td>{'Sí' if row.needs_more_content else 'No'}</td>"
            f"<td>{_mask_text(row.cefr_level)}</td>"
            f"<td>{_mask_text(row.pack_id)}</td>"
            f"<td>{_mask_text(row.suggestion_text)}</td>"
            "</tr>"
        )
    table_body = "".join(body_rows) or '<tr><td colspan="5">Sin respuestas todavía.</td></tr>'
    content = f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<meta name="robots" content="noindex,nofollow"><title>CruciWord feedback</title>
<style>body{{font-family:Arial,sans-serif;margin:16px;color:#111;background:#fff}}table{{border-collapse:collapse;width:100%;margin-top:12px}}th,td{{border:1px solid #999;padding:8px;vertical-align:top;text-align:left}}th{{background:#f3f3f3}}.cards{{display:flex;gap:12px;flex-wrap:wrap}}.card{{border:1px solid #999;padding:10px;min-width:120px}}</style>
</head><body>
<h1>Feedback de packs</h1>
<div class="cards">
  <div class="card"><strong>Total</strong><div>{total}</div></div>
  <div class="card"><strong>Sí falta contenido</strong><div>{yes_count}</div></div>
  <div class="card"><strong>No, así está bien</strong><div>{no_count}</div></div>
</div>
<table><thead><tr><th>Fecha (UTC)</th><th>¿Falta contenido?</th><th>Nivel</th><th>Pack</th><th>Sugerencia</th></tr></thead>
<tbody>{table_body}</tbody></table>
</body></html>"""
    return HTMLResponse(content=content, headers=NO_STORE_HEADERS)
