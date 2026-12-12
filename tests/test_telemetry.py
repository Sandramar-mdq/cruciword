from __future__ import annotations

from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import sessionmaker

from models import AnonTelemetryEvent, AuthTelemetryEvent

ROOT = Path(__file__).resolve().parents[1]


def _anon_payload(**overrides):
    data = {
        "event_id": "evt-anon-0001",
        "anon_session_id": "anon-sess-0001",
        "event_type": "app_open",
        "cefr_level": "A1",
        "pack_id": None,
        "duration_seconds": None,
        "words_solved": None,
        "words_total": None,
        "client_created_at": "2026-12-09T10:00:00Z",
    }
    data.update(overrides)
    return data


def _auth_payload(**overrides):
    data = {
        "event_id": "evt-auth-0001",
        "event_type": "game_start",
        "cefr_level": "A1",
        "pack_id": "A1-P01",
        "duration_seconds": 0,
        "words_solved": 0,
        "words_total": 8,
        "client_created_at": "2026-12-09T10:00:00Z",
    }
    data.update(overrides)
    return data


def _register_and_login(client: TestClient, username: str = "telemetry@example.com") -> dict[str, str]:
    reg = client.post("/api/auth/register", json={"username": username, "password": "secreto123"})
    assert reg.status_code == 201
    login = client.post("/api/auth/login", json={"username": username, "password": "secreto123"})
    assert login.status_code == 200
    token = login.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _teacher_headers(
    client: TestClient,
    admin_headers: dict[str, str],
    username: str = "profe-telemetry@example.com",
) -> dict[str, str]:
    created = client.post(
        "/api/admin/users",
        headers=admin_headers,
        json={"username": username, "password": "secreto123", "role": "teacher"},
    )
    assert created.status_code == 201
    login = client.post(
        "/api/auth/login",
        json={"username": username, "password": "secreto123"},
    )
    assert login.status_code == 200
    return {"Authorization": f"Bearer {login.json()['access_token']}"}


def test_anon_telemetry_stores_without_auth_and_ignores_user_id(
    test_env: tuple[TestClient, sessionmaker],
) -> None:
    client, session_factory = test_env
    payload = _anon_payload(user_id=999, email="nope@example.com")

    res = client.post("/api/telemetry/anon", json=payload)

    assert res.status_code == 200
    assert res.json()["ok"] is True
    assert res.json()["stored"] is True
    with session_factory() as db:
        rows = db.scalars(select(AnonTelemetryEvent)).all()
        assert len(rows) == 1
        row = rows[0]
        assert row.event_id == "evt-anon-0001"
        assert row.anon_session_id == "anon-sess-0001"
        assert row.event_type == "app_open"
        # no user-identifying columns exist on anon table
        assert not hasattr(row, "user_id")


def test_anon_telemetry_is_idempotent_by_event_id(test_env: tuple[TestClient, sessionmaker]) -> None:
    client, session_factory = test_env
    payload = _anon_payload(event_id="evt-anon-dup-1")

    first = client.post("/api/telemetry/anon", json=payload)
    second = client.post("/api/telemetry/anon", json=payload)

    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json()["stored"] is False
    with session_factory() as db:
        assert len(db.scalars(select(AnonTelemetryEvent)).all()) == 1


def test_auth_telemetry_requires_auth(test_env: tuple[TestClient, sessionmaker]) -> None:
    client, _ = test_env

    res = client.post("/api/telemetry/auth", json=_auth_payload())

    assert res.status_code == 401


def test_auth_telemetry_uses_session_user_and_ignores_payload_user_id(
    test_env: tuple[TestClient, sessionmaker],
) -> None:
    client, session_factory = test_env
    headers = _register_and_login(client, "auth-telemetry@example.com")
    payload = _auth_payload(user_id=999999, user_role="admin", user_context="teacher")

    res = client.post("/api/telemetry/auth", json=payload, headers=headers)

    assert res.status_code == 200
    assert res.json()["stored"] is True
    with session_factory() as db:
        rows = db.scalars(select(AuthTelemetryEvent)).all()
        assert len(rows) == 1
        row = rows[0]
        assert row.event_type == "game_start"
        assert row.user_role == "student"
        assert row.user_context == "independent"
        assert row.enrolled_classrooms_count == 0
        assert row.user_id != 999999


def test_auth_telemetry_is_idempotent_by_event_id(test_env: tuple[TestClient, sessionmaker]) -> None:
    client, session_factory = test_env
    headers = _register_and_login(client, "auth-dup@example.com")
    payload = _auth_payload(event_id="evt-auth-dup-1")

    first = client.post("/api/telemetry/auth", json=payload, headers=headers)
    second = client.post("/api/telemetry/auth", json=payload, headers=headers)

    assert first.status_code == 200
    assert second.status_code == 200
    assert second.json()["stored"] is False
    with session_factory() as db:
        assert len(db.scalars(select(AuthTelemetryEvent)).all()) == 1


def test_auth_telemetry_validates_and_persists_classroom(
    test_env: tuple[TestClient, sessionmaker],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    teacher = _teacher_headers(client, admin_headers)
    classroom = client.post(
        "/api/classrooms",
        headers=teacher,
        json={"name": "Telemetría A1"},
    ).json()
    student = _register_and_login(client, "aula-telemetry@example.com")
    joined = client.post(
        "/api/classrooms/join",
        headers=student,
        json={"join_code": classroom["join_code"]},
    )
    assert joined.status_code == 200

    valid = client.post(
        "/api/telemetry/auth",
        headers=student,
        json=_auth_payload(event_id="evt-class-valid", classroom_id=classroom["id"]),
    )
    without = client.post(
        "/api/telemetry/auth",
        headers=student,
        json=_auth_payload(event_id="evt-class-none"),
    )
    foreign = client.post(
        "/api/telemetry/auth",
        headers=student,
        json=_auth_payload(event_id="evt-class-foreign", classroom_id=999999),
    )

    assert valid.status_code == 200
    assert without.status_code == 200
    assert foreign.status_code == 200
    with session_factory() as db:
        valid_row = db.scalar(
            select(AuthTelemetryEvent).where(
                AuthTelemetryEvent.event_id == "evt-class-valid"
            )
        )
        without_row = db.scalar(
            select(AuthTelemetryEvent).where(
                AuthTelemetryEvent.event_id == "evt-class-none"
            )
        )
        foreign_row = db.scalar(
            select(AuthTelemetryEvent).where(
                AuthTelemetryEvent.event_id == "evt-class-foreign"
            )
        )
        assert valid_row is not None
        assert valid_row.classroom_id == classroom["id"]
        assert valid_row.user_context == "classroom_student"
        assert without_row is not None
        assert without_row.classroom_id is None
        assert foreign_row is not None
        assert foreign_row.classroom_id is None


def test_telemetry_tables_are_separated(test_env: tuple[TestClient, sessionmaker]) -> None:
    client, session_factory = test_env
    headers = _register_and_login(client, "separated@example.com")

    anon = client.post("/api/telemetry/anon", json=_anon_payload(event_id="evt-sep-anon"))
    auth = client.post("/api/telemetry/auth", json=_auth_payload(event_id="evt-sep-auth"), headers=headers)

    assert anon.status_code == 200
    assert auth.status_code == 200
    with session_factory() as db:
        anon_rows = db.scalars(select(AnonTelemetryEvent)).all()
        auth_rows = db.scalars(select(AuthTelemetryEvent)).all()
        assert len(anon_rows) == 1
        assert len(auth_rows) == 1
        assert anon_rows[0].event_id == "evt-sep-anon"
        assert auth_rows[0].event_id == "evt-sep-auth"


def test_admin_telemetry_csv_requires_key(test_env: tuple[TestClient, sessionmaker], monkeypatch) -> None:
    client, _session_factory = test_env
    monkeypatch.delenv("ADMIN_FEEDBACK_KEY", raising=False)
    assert client.get("/api/admin/telemetry/anon.csv").status_code == 404
    assert client.get("/api/admin/telemetry/auth.csv").status_code == 404

    monkeypatch.setenv("ADMIN_FEEDBACK_KEY", "secret-key")
    assert client.get("/api/admin/telemetry/anon.csv").status_code == 404
    assert client.get("/api/admin/telemetry/auth.csv?key=wrong").status_code == 404

    headers = _register_and_login(client, "csv@example.com")
    client.post("/api/telemetry/anon", json=_anon_payload(event_id="evt-csv-anon", anon_session_id="anon-csv-1"))
    client.post("/api/telemetry/auth", json=_auth_payload(event_id="evt-csv-auth"), headers=headers)

    anon_csv = client.get("/api/admin/telemetry/anon.csv", headers={"X-Admin-Key": "secret-key"})
    auth_csv = client.get("/api/admin/telemetry/auth.csv?key=secret-key")

    assert anon_csv.status_code == 200
    assert anon_csv.headers["content-type"].startswith("text/csv")
    assert "anon_session_id" in anon_csv.text
    assert "evt-csv-anon" in anon_csv.text
    assert "user_id" not in anon_csv.text.splitlines()[0]

    assert auth_csv.status_code == 200
    assert "user_role" in auth_csv.text
    assert "evt-csv-auth" in auth_csv.text
    assert "classroom_student" in auth_csv.text or "independent" in auth_csv.text


def test_telemetry_client_contract_files_present() -> None:
    telemetry = (ROOT / "static/js/telemetry.js").read_text(encoding="utf-8")
    storage = (ROOT / "static/js/storage.js").read_text(encoding="utf-8")
    app = (ROOT / "static/js/app.js").read_text(encoding="utf-8")
    board = (ROOT / "static/js/board.js").read_text(encoding="utf-8")
    base = (ROOT / "templates/base.html").read_text(encoding="utf-8")
    sw = (ROOT / "static/sw.js").read_text(encoding="utf-8")

    assert "window.CruciTelemetry" in telemetry
    assert "trackAppOpen" in telemetry
    assert "trackGameStart" in telemetry
    assert "trackGameComplete" in telemetry
    assert "trackGameAbandon" in telemetry
    assert "flushPending" in telemetry
    assert "classroom_id" in telemetry
    assert "cleanPositiveInt" in telemetry
    assert "classroom_id" in board
    assert "/api/telemetry/anon" in telemetry
    assert "/api/telemetry/auth" in telemetry
    assert "cruciword:telemetry-anon-id" in storage
    assert "cruciword:telemetry-anon-queue" in storage
    assert "cruciword:telemetry-auth-queue" in storage
    assert "enqueueTelemetry" in storage
    assert "removeTelemetryQueued" in storage
    assert "getTelemetryQueue" in storage
    assert "CruciTelemetry.flushPending" in app
    assert "trackAppOpen" in app
    assert "/static/js/telemetry.js" in base
    assert 'cruciword-static-v43' in sw
    assert "/static/js/telemetry.js" in sw
