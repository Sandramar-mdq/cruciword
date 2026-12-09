from __future__ import annotations

import smtplib
from datetime import datetime, timedelta, timezone

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from models import PackFeedback


def _payload(**overrides):
    data = {
        "client_event_id": "evt-12345678",
        "needs_more_content": True,
        "suggestion_text": "  Mas palabras de comida  ",
        "cefr_level": "A1",
        "pack_id": "A1-P01",
    }
    data.update(overrides)
    return data


def test_pack_feedback_post_saves_yes_and_no(test_env: tuple[TestClient, sessionmaker]) -> None:
    client, session_factory = test_env

    yes = client.post("/api/feedback", json=_payload())
    assert yes.status_code == 200
    assert yes.json()["ok"] is True
    assert yes.json()["stored"] is True

    no = client.post(
        "/api/feedback",
        json=_payload(client_event_id="evt-00000002", needs_more_content=False, suggestion_text=None),
    )
    assert no.status_code == 200

    with session_factory() as db:
        rows = db.scalars(select(PackFeedback).order_by(PackFeedback.id)).all()
        assert len(rows) == 2
        assert rows[0].needs_more_content is True
        assert rows[0].suggestion_text == "Mas palabras de comida"
        assert rows[0].cefr_level == "A1"
        assert rows[0].pack_id == "A1-P01"
        assert rows[1].needs_more_content is False
        assert rows[1].suggestion_text is None


def test_pack_feedback_post_is_idempotent_by_client_event_id(
    test_env: tuple[TestClient, sessionmaker],
) -> None:
    client, session_factory = test_env
    payload = _payload(client_event_id="evt-dup-0001")

    first = client.post("/api/feedback", json=payload)
    second = client.post("/api/feedback", json=payload)

    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json()["stored"] is False
    with session_factory() as db:
        rows = db.scalars(select(PackFeedback)).all()
        assert len(rows) == 1


def test_pack_feedback_admin_requires_key(test_env: tuple[TestClient, sessionmaker], monkeypatch) -> None:
    client, session_factory = test_env
    monkeypatch.delenv("ADMIN_FEEDBACK_KEY", raising=False)
    assert client.get("/api/admin/pack-feedback").status_code == 404

    monkeypatch.setenv("ADMIN_FEEDBACK_KEY", "secret-key")
    assert client.get("/api/admin/pack-feedback").status_code == 404
    assert client.get("/api/admin/pack-feedback?key=wrong").status_code == 404

    with session_factory() as db:
        db.add(
            PackFeedback(
                client_event_id="evt-admin-1",
                needs_more_content=True,
                suggestion_text="Mas viajes",
                cefr_level="A1",
                pack_id="A1-P01",
            )
        )
        db.add(
            PackFeedback(
                client_event_id="evt-admin-2",
                needs_more_content=False,
                suggestion_text=None,
                cefr_level="A2",
                pack_id="A2-P01",
            )
        )
        db.commit()

    ok = client.get("/api/admin/pack-feedback", headers={"X-Admin-Key": "secret-key"})
    assert ok.status_code == 200
    assert "Feedback de packs" in ok.text
    assert "Sí falta contenido" in ok.text
    assert "Mas viajes" in ok.text
    assert "A1-P01" in ok.text


def test_notify_daily_feedback_script_zero_and_send(monkeypatch, test_env: tuple[TestClient, sessionmaker]) -> None:
    _client, session_factory = test_env
    import scripts.notify_daily_feedback as notify

    sent = {}

    class DummySMTP:
        def __init__(self, host, port, timeout=None):
            sent["host"] = host
            sent["port"] = port
            sent["timeout"] = timeout

        def __enter__(self):
            return self

        def __exit__(self, exc_type, exc, tb):
            return False

        def starttls(self):
            sent["starttls"] = True

        def login(self, user, password):
            sent["login"] = (user, password)

        def send_message(self, message):
            sent["message"] = message

    monkeypatch.setattr(notify, "SessionLocal", session_factory)
    monkeypatch.setenv("SMTP_HOST", "smtp.example.com")
    monkeypatch.setenv("SMTP_PORT", "587")
    monkeypatch.setenv("SMTP_USER", "bot@example.com")
    monkeypatch.setenv("SMTP_PASSWORD", "pass")
    monkeypatch.setenv("FEEDBACK_NOTIFY_TO", "team@example.com")
    monkeypatch.setattr(smtplib, "SMTP", DummySMTP)

    assert notify.main() == 0
    assert "message" not in sent

    with session_factory() as db:
        db.add(
            PackFeedback(
                client_event_id="evt-n1",
                needs_more_content=True,
                suggestion_text="Mas comida",
                cefr_level="A1",
                pack_id="A1-P01",
                created_at=datetime.now(timezone.utc),
            )
        )
        db.add(
            PackFeedback(
                client_event_id="evt-old",
                needs_more_content=True,
                suggestion_text="Viejo",
                created_at=datetime.now(timezone.utc) - timedelta(hours=30),
            )
        )
        db.commit()

    assert notify.main() == 0
    assert sent["host"] == "smtp.example.com"
    assert sent["login"] == ("bot@example.com", "pass")
    msg = sent["message"]
    assert msg["Subject"] == "CruciWord: 1 sugerencias nuevas de vocabulario"
    assert "Mas comida" in msg.get_content()
    assert "Viejo" not in msg.get_content()


def test_notify_daily_feedback_script_requires_env(monkeypatch, test_env: tuple[TestClient, sessionmaker]) -> None:
    _client, session_factory = test_env
    import scripts.notify_daily_feedback as notify

    monkeypatch.setattr(notify, "SessionLocal", session_factory)
    monkeypatch.delenv("FEEDBACK_NOTIFY_TO", raising=False)
    monkeypatch.delenv("SMTP_HOST", raising=False)
    with session_factory() as db:
        db.add(
            PackFeedback(
                client_event_id="evt-env",
                needs_more_content=True,
                suggestion_text="Hola",
                created_at=datetime.now(timezone.utc),
            )
        )
        db.commit()
    try:
        notify.main()
    except SystemExit as exc:
        assert "Falta la variable" in str(exc)
    else:
        raise AssertionError("expected SystemExit")
