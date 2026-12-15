from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from models import TeacherEnablementCode, User, UserRole

PASSWORD = "secreto"


def _register_and_login(client: TestClient, email: str, password: str = PASSWORD) -> dict[str, str]:
    reg = client.post("/api/auth/register", json={"username": email, "password": password, "role": "student"})
    assert reg.status_code == 201
    token = client.post("/api/auth/login", json={"username": email, "password": password}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_admin_generates_and_lists_teacher_codes(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env

    created = client.post("/api/admin/teacher-codes", headers=admin_headers)
    assert created.status_code == 201
    body = created.json()
    assert body["status"] == "available"
    assert len(body["code"]) >= 6
    assert body["redeemed_by_user_id"] is None

    listed = client.get("/api/admin/teacher-codes", headers=admin_headers)
    assert listed.status_code == 200
    assert any(item["code"] == body["code"] for item in listed.json())

    with session_factory() as db:
        row = db.scalar(select(TeacherEnablementCode).where(TeacherEnablementCode.code == body["code"]))
        assert row is not None
        assert row.revoked_at is None


def test_student_redeems_code_and_becomes_teacher(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    student_headers = _register_and_login(client, "alumno@example.com")
    code = client.post("/api/admin/teacher-codes", headers=admin_headers).json()["code"]

    redeemed = client.post("/api/users/me/teacher-code/redeem", headers=student_headers, json={"code": code.lower()})
    assert redeemed.status_code == 200
    body = redeemed.json()
    assert body["user"]["role"] == "teacher"
    assert "acceso docente" in body["message"].lower()

    me = client.get("/api/users/me", headers=student_headers)
    assert me.status_code == 200
    assert me.json()["role"] == "teacher"

    with session_factory() as db:
        user = db.scalar(select(User).where(User.email == "alumno@example.com"))
        assert user is not None
        assert user.role == UserRole.TEACHER


def test_invalid_used_and_revoked_codes_return_clear_errors(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    student_headers = _register_and_login(client, "alumno2@example.com")
    other_headers = _register_and_login(client, "alumno3@example.com")

    invalid = client.post("/api/users/me/teacher-code/redeem", headers=student_headers, json={"code": "NOEXISTE"})
    assert invalid.status_code == 404
    assert "no es válido" in invalid.json()["detail"].lower()

    code = client.post("/api/admin/teacher-codes", headers=admin_headers).json()
    used = client.post("/api/users/me/teacher-code/redeem", headers=student_headers, json={"code": code["code"]})
    assert used.status_code == 200
    reused = client.post("/api/users/me/teacher-code/redeem", headers=other_headers, json={"code": code["code"]})
    assert reused.status_code == 409
    assert "ya fue usado" in reused.json()["detail"].lower()

    code2 = client.post("/api/admin/teacher-codes", headers=admin_headers).json()
    revoked = client.post(f"/api/admin/teacher-codes/{code2['id']}/revoke", headers=admin_headers)
    assert revoked.status_code == 200
    assert revoked.json()["status"] == "revoked"
    redeem_revoked = client.post("/api/users/me/teacher-code/redeem", headers=other_headers, json={"code": code2["code"]})
    assert redeem_revoked.status_code == 409
    assert "ya no estádisponible" in redeem_revoked.json()["detail"].lower()


def test_non_student_cannot_redeem_teacher_code(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    code = client.post("/api/admin/teacher-codes", headers=admin_headers).json()["code"]

    admin_redeem = client.post("/api/users/me/teacher-code/redeem", headers=admin_headers, json={"code": code})
    assert admin_redeem.status_code == 403
