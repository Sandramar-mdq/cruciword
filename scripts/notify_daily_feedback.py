from __future__ import annotations

import json
import os
import smtplib
import sys
from datetime import datetime, timedelta, timezone
from email.message import EmailMessage
from pathlib import Path

from sqlalchemy import func, select

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.db.database import SessionLocal
from models import PackFeedback


def _load_dotenv(path: Path) -> None:
    if not path.exists():
        return
    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        if not key or key in os.environ:
            continue
        cleaned = value.strip().strip('"').strip("'")
        os.environ[key] = cleaned


def _required(name: str) -> str:
    value = (os.getenv(name) or "").strip()
    if not value:
        raise SystemExit(f"Falta la variable de entorno {name}.")
    return value


def _cutoff() -> datetime:
    return datetime.now(timezone.utc) - timedelta(hours=24)


def _fetch_recent(db, cutoff: datetime):
    total = int(
        db.scalar(select(func.count()).select_from(PackFeedback).where(PackFeedback.created_at >= cutoff)) or 0
    )
    yes_count = int(
        db.scalar(
            select(func.count())
            .select_from(PackFeedback)
            .where(PackFeedback.created_at >= cutoff)
            .where(PackFeedback.needs_more_content.is_(True))
        )
        or 0
    )
    rows = db.scalars(
        select(PackFeedback)
        .where(PackFeedback.created_at >= cutoff)
        .order_by(PackFeedback.created_at.desc(), PackFeedback.id.desc())
    ).all()
    suggestions = []
    for row in rows:
        text = (row.suggestion_text or "").strip()
        if text:
            suggestions.append(
                {
                    "created_at": row.created_at.isoformat() if row.created_at else "",
                    "cefr_level": row.cefr_level,
                    "pack_id": row.pack_id,
                    "text": text,
                }
            )
    return {"total": total, "yes_count": yes_count, "no_count": max(total - yes_count, 0), "suggestions": suggestions}


def _build_message(payload: dict[str, object], recipient: str, sender: str) -> EmailMessage:
    total = int(payload.get("total") or 0)
    yes_count = int(payload.get("yes_count") or 0)
    no_count = int(payload.get("no_count") or 0)
    suggestions = payload.get("suggestions") or []
    lines = [
        "Resumen de las últimas 24 horas",
        "",
        f"Total de respuestas: {total}",
        f"Sí falta contenido: {yes_count}",
        f"No, así está bien: {no_count}",
        "",
        "Sugerencias:",
    ]
    if suggestions:
        for item in suggestions:
            meta = " / ".join(part for part in [item.get("cefr_level"), item.get("pack_id")] if part)
            prefix = f"- [{meta}] " if meta else "- "
            lines.append(prefix + str(item.get("text") or "").strip())
    else:
        lines.append("- (Sin texto de sugerencia)")
    msg = EmailMessage()
    msg["Subject"] = f"CruciWord: {total} sugerencias nuevas de vocabulario"
    msg["From"] = sender
    msg["To"] = recipient
    msg.set_content("\n".join(lines))
    return msg


def _send_email(message: EmailMessage) -> None:
    host = _required("SMTP_HOST")
    port = int((os.getenv("SMTP_PORT") or "587").strip() or "587")
    user = _required("SMTP_USER")
    password = _required("SMTP_PASSWORD")
    with smtplib.SMTP(host, port, timeout=20) as smtp:
        smtp.starttls()
        smtp.login(user, password)
        smtp.send_message(message)


def main() -> int:
    _load_dotenv(ROOT / ".env")
    cutoff = _cutoff()
    with SessionLocal() as db:
        payload = _fetch_recent(db, cutoff)
    if int(payload["total"]) <= 0:
        return 0
    recipient = _required("FEEDBACK_NOTIFY_TO")
    sender = (os.getenv("SMTP_USER") or recipient).strip()
    message = _build_message(payload, recipient=recipient, sender=sender)
    _send_email(message)
    print(json.dumps({"sent": True, "total": payload["total"]}, ensure_ascii=False))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
