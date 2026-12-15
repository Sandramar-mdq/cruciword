from __future__ import annotations

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from app.api.routes import classrooms as classrooms_module
from app.services.classroom_service import (
    JOIN_CODE_ALPHABET,
    MAX_ACTIVE_CLASSROOMS_PER_TEACHER,
    MAX_STUDENTS_PER_CLASSROOM,
    generate_join_code,
)
from models import Classroom, ClassroomStatus, User, student_classrooms

TEACHER_EMAIL = "profe@example.com"
STUDENT_EMAIL = "ana@example.com"
OTHER_TEACHER_EMAIL = "otra@example.com"
PASSWORD = "secreto"


def _auth_headers(
    client: TestClient,
    email: str,
    role: str = "student",
    admin_auth: dict[str, str] | None = None,
) -> dict[str, str]:
    if role == "teacher":
        assert admin_auth is not None
        created = client.post(
            "/api/admin/users",
            headers=admin_auth,
            json={"username": email, "password": PASSWORD, "role": "teacher"},
        )
        assert created.status_code == 201
    else:
        registered = client.post(
            "/api/auth/register",
            json={"username": email, "password": PASSWORD, "role": "student"},
        )
        assert registered.status_code == 201

    token = client.post(
        "/api/auth/login",
        json={"username": email, "password": PASSWORD},
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _create_classroom(
    client: TestClient,
    headers: dict[str, str],
    name: str,
    description: str | None = None,
) -> dict[str, object]:
    response = client.post(
        "/api/classrooms",
        headers=headers,
        json={"name": name, "description": description},
    )
    assert response.status_code == 201
    body: dict[str, object] = response.json()
    return body


def test_generate_join_code_uses_safe_alphabet() -> None:
    code = generate_join_code()

    assert len(code) == 6
    assert set(code) <= set(JOIN_CODE_ALPHABET)
    assert not set(code) & set("IO01")

    with pytest.raises(ValueError):
        generate_join_code(0)


def test_teacher_creates_classroom(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)

    response = client.post(
        "/api/classrooms",
        headers=headers,
        json={"name": "Inglés A1", "description": "Grupo de lectoescritura"},
    )
    body = response.json()

    assert response.status_code == 201
    assert body["name"] == "Inglés A1"
    assert body["description"] == "Grupo de lectoescritura"
    assert len(body["join_code"]) == 6
    assert set(body["join_code"]) <= set(JOIN_CODE_ALPHABET)

    with session_factory() as db:
        teacher = db.scalar(select(User).where(User.email == TEACHER_EMAIL))
        classroom = db.get(Classroom, body["id"])
        assert teacher is not None
        assert classroom is not None
        assert classroom.invite_code == body["join_code"]
        assert classroom.description == "Grupo de lectoescritura"
        assert classroom.teacher_id == teacher.id


def test_student_cannot_create_classroom(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = test_env
    headers = _auth_headers(client, STUDENT_EMAIL)

    response = client.post(
        "/api/classrooms",
        headers=headers,
        json={"name": "Aula prohibida"},
    )

    assert response.status_code == 403


def test_create_classroom_requires_auth(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = test_env

    response = client.post("/api/classrooms", json={"name": "Sin token"})

    assert response.status_code == 401


def test_teacher_lists_only_own_classrooms(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    teacher_headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    other_headers = _auth_headers(
        client, OTHER_TEACHER_EMAIL, "teacher", admin_auth=admin_headers
    )
    own = _create_classroom(client, teacher_headers, "Propias")
    _create_classroom(client, other_headers, "Ajena")

    response = client.get("/api/classrooms", headers=teacher_headers)

    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [own["id"]]


def test_student_lists_only_joined_classrooms(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    teacher_headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    student_headers = _auth_headers(client, STUDENT_EMAIL)
    joined = _create_classroom(client, teacher_headers, "Unida")
    _create_classroom(client, teacher_headers, "No unida")

    join_response = client.post(
        "/api/classrooms/join",
        headers=student_headers,
        json={"join_code": joined["join_code"]},
    )
    assert join_response.status_code == 200

    response = client.get("/api/classrooms", headers=student_headers)

    assert response.status_code == 200
    assert [item["id"] for item in response.json()] == [joined["id"]]


def test_join_classroom_normalizes_code_and_persists_membership(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    teacher_headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    student_headers = _auth_headers(client, STUDENT_EMAIL)
    classroom = _create_classroom(client, teacher_headers, "Frutas")

    response = client.post(
        "/api/classrooms/join",
        headers=student_headers,
        json={"join_code": f"  {str(classroom['join_code']).lower()}  "},
    )

    assert response.status_code == 200
    assert response.json() == {**classroom, "student_count": 1}

    with session_factory() as db:
        student = db.scalar(select(User).where(User.email == STUDENT_EMAIL))
        assert student is not None
        membership = db.scalar(
            select(student_classrooms.c.student_id).where(
                student_classrooms.c.student_id == student.id,
                student_classrooms.c.classroom_id == classroom["id"],
            )
        )
        assert membership == student.id


def test_join_classroom_is_idempotent(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    teacher_headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    student_headers = _auth_headers(client, STUDENT_EMAIL)
    classroom = _create_classroom(client, teacher_headers, "Idempotente")

    first = client.post(
        "/api/classrooms/join",
        headers=student_headers,
        json={"join_code": classroom["join_code"]},
    )
    second = client.post(
        "/api/classrooms/join",
        headers=student_headers,
        json={"join_code": classroom["join_code"]},
    )

    expected = {**classroom, "student_count": 1}

    assert first.status_code == 200
    assert second.status_code == 200
    assert first.json() == expected
    assert second.json() == expected

    with session_factory() as db:
        student = db.scalar(select(User).where(User.email == STUDENT_EMAIL))
        assert student is not None
        rows = db.execute(
            select(student_classrooms.c.student_id).where(
                student_classrooms.c.student_id == student.id,
                student_classrooms.c.classroom_id == classroom["id"],
            )
        ).all()
        assert len(rows) == 1


@pytest.mark.parametrize("code", ["NOEXISTE", "I0O1!!"])
def test_join_unknown_or_invalid_code_returns_404(
    test_env: tuple[TestClient, sessionmaker[Session]],
    code: str,
) -> None:
    client, _ = test_env
    headers = _auth_headers(client, STUDENT_EMAIL)

    response = client.post(
        "/api/classrooms/join",
        headers=headers,
        json={"join_code": code},
    )

    assert response.status_code == 404


def test_join_classroom_requires_auth(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    teacher_headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    classroom = _create_classroom(client, teacher_headers, "Privada")

    response = client.post(
        "/api/classrooms/join",
        json={"join_code": classroom["join_code"]},
    )

    assert response.status_code == 401


def test_classroom_detail_is_visible_to_owner_and_enrolled_student(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    teacher_headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    student_headers = _auth_headers(client, STUDENT_EMAIL)
    classroom = _create_classroom(client, teacher_headers, "Detalle")
    joined = client.post(
        "/api/classrooms/join",
        headers=student_headers,
        json={"join_code": classroom["join_code"]},
    )
    assert joined.status_code == 200

    for headers in (teacher_headers, student_headers):
        response = client.get(f"/api/classrooms/{classroom['id']}", headers=headers)
        assert response.status_code == 200
        body = response.json()
        assert body["id"] == classroom["id"]
        assert body["student_count"] == 1
        assert [student["username"] for student in body["students"]] == [STUDENT_EMAIL]


def test_classroom_detail_is_hidden_from_outsider(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    teacher_headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    outsider_headers = _auth_headers(client, "outsider@example.com")
    classroom = _create_classroom(client, teacher_headers, "Oculta")

    response = client.get(f"/api/classrooms/{classroom['id']}", headers=outsider_headers)

    assert response.status_code == 404


def test_admin_cannot_manage_teacher_classrooms(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    teacher_headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    classroom = _create_classroom(client, teacher_headers, "Global")

    listed = client.get("/api/classrooms", headers=admin_headers)
    patched = client.patch(
        f"/api/classrooms/{classroom['id']}",
        headers=admin_headers,
        json={"name": "Renombrada por admin", "status": "archived"},
    )
    detail = client.get(f"/api/classrooms/{classroom['id']}", headers=admin_headers)
    created = client.post("/api/classrooms", headers=admin_headers, json={"name": "Admin aula"})

    assert listed.status_code == 403
    assert patched.status_code == 403
    assert detail.status_code == 404
    assert created.status_code == 403

    with session_factory() as db:
        stored = db.get(Classroom, classroom["id"])
        assert stored is not None
        assert stored.name == "Global"
        assert stored.status == ClassroomStatus.ACTIVE


def test_teacher_cannot_patch_foreign_classroom(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    teacher_headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    other_headers = _auth_headers(
        client, OTHER_TEACHER_EMAIL, "teacher", admin_auth=admin_headers
    )
    foreign = _create_classroom(client, other_headers, "Ajena")

    response = client.patch(
        f"/api/classrooms/{foreign['id']}",
        headers=teacher_headers,
        json={"name": "Invasivo"},
    )

    assert response.status_code == 404


def test_student_cannot_patch_classroom(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    teacher_headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    student_headers = _auth_headers(client, STUDENT_EMAIL)
    classroom = _create_classroom(client, teacher_headers, "Protegida")

    response = client.patch(
        f"/api/classrooms/{classroom['id']}",
        headers=student_headers,
        json={"name": "Prohibido"},
    )

    assert response.status_code == 403


def test_patch_regenerates_join_code(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    teacher_headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    classroom = _create_classroom(client, teacher_headers, "Rotación")

    response = client.patch(
        f"/api/classrooms/{classroom['id']}",
        headers=teacher_headers,
        json={"regenerate_code": True},
    )
    new_code = response.json()["join_code"]

    assert response.status_code == 200
    assert new_code != classroom["join_code"]
    assert len(new_code) == 6
    assert set(str(new_code)) <= set(JOIN_CODE_ALPHABET)

    with session_factory() as db:
        stored = db.get(Classroom, classroom["id"])
        assert stored is not None
        assert stored.invite_code == new_code


def test_patch_can_archive_and_reactivate_classroom(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    teacher_headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    student_headers = _auth_headers(client, STUDENT_EMAIL)
    classroom = _create_classroom(client, teacher_headers, "Archivo")

    archived = client.patch(
        f"/api/classrooms/{classroom['id']}",
        headers=teacher_headers,
        json={"status": "archived"},
    )
    rejected = client.post(
        "/api/classrooms/join",
        headers=student_headers,
        json={"join_code": classroom["join_code"]},
    )
    hidden = client.get("/api/classrooms", headers=teacher_headers)
    visible = client.get("/api/classrooms?include_archived=true", headers=teacher_headers)

    assert archived.status_code == 200
    assert archived.json()["status"] == "archived"
    assert rejected.status_code == 404
    assert classroom["id"] not in [item["id"] for item in hidden.json()]
    assert classroom["id"] in [item["id"] for item in visible.json()]

    reactivated = client.patch(
        f"/api/classrooms/{classroom['id']}",
        headers=teacher_headers,
        json={"status": "active"},
    )
    joined = client.post(
        "/api/classrooms/join",
        headers=student_headers,
        json={"join_code": classroom["join_code"]},
    )

    assert reactivated.status_code == 200
    assert joined.status_code == 200


def test_enrolled_endpoint_lists_only_joined_classrooms(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    teacher_headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    student_headers = _auth_headers(client, STUDENT_EMAIL)
    joined = _create_classroom(client, teacher_headers, "Matriculada")
    _create_classroom(client, teacher_headers, "No matriculada")
    assert client.post(
        "/api/classrooms/join",
        headers=student_headers,
        json={"join_code": joined["join_code"]},
    ).status_code == 200

    student_response = client.get("/api/classrooms/enrolled", headers=student_headers)
    teacher_response = client.get("/api/classrooms/enrolled", headers=teacher_headers)

    assert student_response.status_code == 200
    assert [item["id"] for item in student_response.json()] == [joined["id"]]
    assert teacher_response.status_code == 200
    assert teacher_response.json() == []


def test_admin_cannot_list_classrooms_as_teacher(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    teacher_headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    _create_classroom(client, teacher_headers, "Uno")

    response = client.get("/api/classrooms", headers=admin_headers)

    assert response.status_code == 403


def test_create_classroom_retries_colliding_code(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, _ = test_env
    teacher_headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_headers)
    existing = _create_classroom(client, teacher_headers, "Primera")
    codes = iter([str(existing["join_code"]), "M7K2Q9"])
    monkeypatch.setattr(classrooms_module, "generate_join_code", lambda: next(codes))

    response = client.post(
        "/api/classrooms",
        headers=teacher_headers,
        json={"name": "Segunda"},
    )

    assert response.status_code == 201
    assert response.json()["join_code"] == "M7K2Q9"


def test_create_classroom_reports_exhausted_codes(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, _ = test_env
    teacher_headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_headers)
    existing = _create_classroom(client, teacher_headers, "Primera")
    monkeypatch.setattr(
        classrooms_module,
        "generate_join_code",
        lambda: str(existing["join_code"]),
    )

    response = client.post(
        "/api/classrooms",
        headers=teacher_headers,
        json={"name": "Sin código"},
    )

    assert response.status_code == 409


def test_patch_regenerate_retries_colliding_code(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    client, _ = test_env
    teacher_headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_headers)
    own = _create_classroom(client, teacher_headers, "Propia")
    foreign = _create_classroom(client, teacher_headers, "Otra propia")
    codes = iter([str(foreign["join_code"]), "Q8Z4K2"])
    monkeypatch.setattr(classrooms_module, "generate_join_code", lambda: next(codes))

    response = client.patch(
        f"/api/classrooms/{own['id']}",
        headers=teacher_headers,
        json={"regenerate_code": True},
    )

    assert response.status_code == 200
    assert response.json()["join_code"] == "Q8Z4K2"


def test_teacher_is_limited_to_five_active_classrooms(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    teacher_headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_headers)

    for index in range(MAX_ACTIVE_CLASSROOMS_PER_TEACHER):
        _create_classroom(client, teacher_headers, f"Aula {index + 1}")

    response = client.post(
        "/api/classrooms",
        headers=teacher_headers,
        json={"name": "Aula de más"},
    )

    assert response.status_code == 409
    detail = response.json()["detail"].lower()
    assert str(MAX_ACTIVE_CLASSROOMS_PER_TEACHER) in detail
    assert "archivar" in detail
    assert "prohibido" not in detail

    listed = client.get("/api/classrooms", headers=teacher_headers)
    assert len(listed.json()) == MAX_ACTIVE_CLASSROOMS_PER_TEACHER


def test_archived_classroom_frees_a_slot_for_teacher(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    teacher_headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_headers)
    classrooms = [
        _create_classroom(client, teacher_headers, f"Aula {index + 1}")
        for index in range(MAX_ACTIVE_CLASSROOMS_PER_TEACHER)
    ]

    archived = client.patch(
        f"/api/classrooms/{classrooms[0]['id']}",
        headers=teacher_headers,
        json={"status": "archived"},
    )
    assert archived.status_code == 200

    response = client.post(
        "/api/classrooms",
        headers=teacher_headers,
        json={"name": "Aula nueva"},
    )

    assert response.status_code == 201


def test_classroom_keeps_student_cap_and_idempotency(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    teacher_headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_headers)
    classroom = _create_classroom(client, teacher_headers, "Aula con cupo")
    join_code = str(classroom["join_code"])

    student_headers = [
        _auth_headers(client, f"alumno{index}@example.com")
        for index in range(MAX_STUDENTS_PER_CLASSROOM)
    ]
    for headers in student_headers:
        joined = client.post(
            "/api/classrooms/join",
            headers=headers,
            json={"join_code": join_code},
        )
        assert joined.status_code == 200

    rejoin = client.post(
        "/api/classrooms/join",
        headers=student_headers[0],
        json={"join_code": join_code},
    )
    assert rejoin.status_code == 200
    assert rejoin.json()["student_count"] == MAX_STUDENTS_PER_CLASSROOM

    extra_headers = _auth_headers(client, "alumno-extra@example.com")
    rejected = client.post(
        "/api/classrooms/join",
        headers=extra_headers,
        json={"join_code": join_code},
    )

    assert rejected.status_code == 409
    detail = rejected.json()["detail"].lower()
    assert str(MAX_STUDENTS_PER_CLASSROOM) in detail
    assert "docente" in detail
    assert "prohibido" not in detail

    detail_response = client.get(
        f"/api/classrooms/{classroom['id']}",
        headers=teacher_headers,
    )
    assert detail_response.json()["student_count"] == MAX_STUDENTS_PER_CLASSROOM
    assert len(detail_response.json()["students"]) == MAX_STUDENTS_PER_CLASSROOM

def test_student_can_leave_classroom(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    teacher_headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    student_headers = _auth_headers(client, STUDENT_EMAIL)
    classroom = _create_classroom(client, teacher_headers, "Para salir")
    joined = client.post(
        "/api/classrooms/join",
        headers=student_headers,
        json={"join_code": classroom["join_code"]},
    )
    assert joined.status_code == 200

    left = client.delete(f"/api/classrooms/{classroom['id']}/membership", headers=student_headers)
    assert left.status_code == 204

    detail = client.get(f"/api/classrooms/{classroom['id']}", headers=teacher_headers)
    assert detail.status_code == 200
    assert detail.json()["student_count"] == 0


def test_teacher_can_remove_student_from_own_classroom(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    teacher_headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    student_headers = _auth_headers(client, STUDENT_EMAIL)
    classroom = _create_classroom(client, teacher_headers, "Aula")
    assert client.post(
        "/api/classrooms/join",
        headers=student_headers,
        json={"join_code": classroom["join_code"]},
    ).status_code == 200
    me = client.get("/api/users/me", headers=student_headers).json()

    removed = client.delete(
        f"/api/classrooms/{classroom['id']}/students/{me['id']}",
        headers=teacher_headers,
    )
    assert removed.status_code == 204

    listed = client.get(f"/api/classrooms/{classroom['id']}", headers=teacher_headers)
    assert listed.json()["student_count"] == 0

