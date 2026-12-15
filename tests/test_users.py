from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from models import User

PASSWORD = "secreto"


def _register_and_login(client: TestClient, email: str) -> dict[str, str]:
    reg = client.post("/api/auth/register", json={"username": email, "password": PASSWORD, "role": "student"})
    assert reg.status_code == 201
    token = client.post("/api/auth/login", json={"username": email, "password": PASSWORD}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_student_can_delete_own_account(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = test_env
    headers = _register_and_login(client, "borrar@example.com")

    deleted = client.delete("/api/users/me", headers=headers)
    assert deleted.status_code == 204

    me = client.get("/api/users/me", headers=headers)
    assert me.status_code == 401

    with session_factory() as db:
        user = db.scalar(select(User).where(User.email == "borrar@example.com"))
        assert user is None


def test_teacher_or_admin_cannot_delete_account_via_student_endpoint(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env

    # admin
    res_admin = client.delete("/api/users/me", headers=admin_headers)
    assert res_admin.status_code == 403

    # teacher
    created = client.post(
        "/api/admin/users",
        headers=admin_headers,
        json={"username": "profe-borrar@example.com", "password": PASSWORD, "role": "teacher"},
    )
    assert created.status_code == 201
    token = client.post("/api/auth/login", json={"username": "profe-borrar@example.com", "password": PASSWORD}).json()["access_token"]
    res_teacher = client.delete("/api/users/me", headers={"Authorization": f"Bearer {token}"})
    assert res_teacher.status_code == 403
