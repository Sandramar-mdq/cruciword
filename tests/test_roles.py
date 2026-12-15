from __future__ import annotations

import pytest
from fastapi import HTTPException
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.api.deps import (
    get_current_active_user,
    get_current_teacher_user,
    require_admin,
)
from app.core.config import Settings
from app.core.security import verify_password
from app.db import seed as seed_module
from app.db.seed import seed
from models import User, UserRole

STUDENT_EMAIL = "roles-student@example.com"
TEACHER_EMAIL = "roles-teacher@example.com"
SEEDED_ADMIN_EMAIL = "roles-admin@example.com"
PASSWORD = "secreto"


def _register(client: TestClient, email: str) -> None:
    response = client.post(
        "/api/auth/register",
        json={"username": email, "password": PASSWORD},
    )
    assert response.status_code == 201


def _bearer(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


def _login(client: TestClient, email: str) -> str:
    response = client.post(
        "/api/auth/login",
        json={"username": email, "password": PASSWORD},
    )
    assert response.status_code == 200
    token: str = response.json()["access_token"]
    return token


def test_public_registration_keeps_student_role(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = test_env

    _register(client, STUDENT_EMAIL)

    with session_factory() as db:
        user = db.scalar(select(User).where(User.email == STUDENT_EMAIL))
        assert user is not None
        assert user.role == UserRole.STUDENT


def test_public_registration_rejects_teacher_role(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = test_env

    response = client.post(
        "/api/auth/register",
        json={"username": TEACHER_EMAIL, "password": PASSWORD, "role": "teacher"},
    )

    assert response.status_code == 422
    with session_factory() as db:
        assert db.scalar(select(User).where(User.email == TEACHER_EMAIL)) is None


def test_admin_creates_teacher_account(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env

    response = client.post(
        "/api/admin/users",
        headers=admin_headers,
        json={"username": TEACHER_EMAIL, "password": PASSWORD, "role": "teacher"},
    )

    assert response.status_code == 201
    assert response.json()["role"] == "teacher"
    with session_factory() as db:
        user = db.scalar(select(User).where(User.email == TEACHER_EMAIL))
        assert user is not None
        assert user.role == UserRole.TEACHER


def test_admin_enabled_teacher_can_create_classroom(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    created = client.post(
        "/api/admin/users",
        headers=admin_headers,
        json={"username": TEACHER_EMAIL, "password": PASSWORD, "role": "teacher"},
    )
    assert created.status_code == 201

    response = client.post(
        "/api/classrooms",
        headers=_bearer(_login(client, TEACHER_EMAIL)),
        json={"name": "Aula habilitada"},
    )

    assert response.status_code == 201


def test_student_cannot_use_admin_endpoint(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = test_env
    _register(client, STUDENT_EMAIL)

    response = client.post(
        "/api/admin/users",
        headers=_bearer(_login(client, STUDENT_EMAIL)),
        json={"username": TEACHER_EMAIL, "password": PASSWORD, "role": "teacher"},
    )

    assert response.status_code == 403


def test_teacher_cannot_use_admin_endpoint(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    created = client.post(
        "/api/admin/users",
        headers=admin_headers,
        json={"username": TEACHER_EMAIL, "password": PASSWORD, "role": "teacher"},
    )
    assert created.status_code == 201

    response = client.post(
        "/api/admin/users",
        headers=_bearer(_login(client, TEACHER_EMAIL)),
        json={
            "username": "otro@example.com",
            "password": PASSWORD,
            "role": "teacher",
        },
    )

    assert response.status_code == 403


def test_admin_endpoint_requires_authentication(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = test_env

    response = client.post(
        "/api/admin/users",
        json={"username": TEACHER_EMAIL, "password": PASSWORD, "role": "teacher"},
    )

    assert response.status_code == 401


def test_admin_cannot_access_teacher_classroom_routes(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env

    response = client.post(
        "/api/classrooms",
        headers=admin_headers,
        json={"name": "Aula administrada"},
    )

    assert response.status_code == 403


def test_get_current_active_user_returns_user() -> None:
    user = User(email=STUDENT_EMAIL, hashed_password="hash", role=UserRole.STUDENT)

    assert get_current_active_user(user) is user


def test_get_current_teacher_user_allows_teacher_only() -> None:
    teacher = User(email=TEACHER_EMAIL, hashed_password="hash", role=UserRole.TEACHER)
    admin = User(email=SEEDED_ADMIN_EMAIL, hashed_password="hash", role=UserRole.ADMIN)

    assert get_current_teacher_user(teacher) is teacher
    with pytest.raises(HTTPException) as exc_info:
        get_current_teacher_user(admin)
    assert exc_info.value.status_code == 403


def test_get_current_teacher_user_rejects_student() -> None:
    student = User(email=STUDENT_EMAIL, hashed_password="hash", role=UserRole.STUDENT)

    with pytest.raises(HTTPException) as exc_info:
        get_current_teacher_user(student)

    assert exc_info.value.status_code == 403


def test_require_admin_allows_only_admin() -> None:
    admin = User(email=SEEDED_ADMIN_EMAIL, hashed_password="hash", role=UserRole.ADMIN)
    teacher = User(email=TEACHER_EMAIL, hashed_password="hash", role=UserRole.TEACHER)

    assert require_admin(admin) is admin
    with pytest.raises(HTTPException) as exc_info:
        require_admin(teacher)

    assert exc_info.value.status_code == 403


def test_seed_admin_from_settings_is_idempotent(
    test_env: tuple[TestClient, sessionmaker[Session]],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _, session_factory = test_env
    settings = Settings(ADMIN_EMAIL=SEEDED_ADMIN_EMAIL, ADMIN_PASSWORD=PASSWORD)
    monkeypatch.setattr(seed_module, "get_settings", lambda: settings)

    with session_factory() as db:
        seed(db)
    with session_factory() as db:
        seed(db)

    with session_factory() as db:
        admins = db.scalars(
            select(User).where(User.email == SEEDED_ADMIN_EMAIL)
        ).all()
        assert len(admins) == 1
        assert admins[0].role == UserRole.ADMIN
        assert verify_password(PASSWORD, admins[0].hashed_password)
