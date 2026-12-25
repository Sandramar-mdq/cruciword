from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from models import (
    Level,
    Puzzle,
    Word,
    WordList,
    classroom_word_lists,
    word_list_words,
)

TEACHER_EMAIL = "profe-asigna@example.com"
OTHER_TEACHER_EMAIL = "otra-asigna@example.com"
STUDENT_EMAIL = "ana-asigna@example.com"
OUTSIDER_EMAIL = "fuera-asigna@example.com"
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
) -> dict[str, object]:
    response = client.post(
        "/api/classrooms",
        headers=headers,
        json={"name": name},
    )
    assert response.status_code == 201
    body: dict[str, object] = response.json()
    return body


def _seed_word(
    session_factory: sessionmaker[Session],
    word: str,
    translation: str,
) -> int:
    with session_factory() as db:
        item = Word(
            word=word,
            translation=translation,
            level=Level.A1,
            theme="Daily life",
            definition_en=f"Definition of {word}.",
        )
        db.add(item)
        db.commit()
        db.refresh(item)
        return int(item.id)


def _create_word_list(
    client: TestClient,
    headers: dict[str, str],
    classroom_id: object,
    name: str,
    word_ids: list[int],
) -> dict[str, object]:
    response = client.post(
        f"/api/classrooms/{classroom_id}/word-lists",
        headers=headers,
        json={"name": name, "word_ids": word_ids},
    )
    assert response.status_code == 201
    body: dict[str, object] = response.json()
    return body


def test_teacher_assigns_existing_lists_to_own_classroom(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    origin = _create_classroom(client, headers, "Origen")
    target = _create_classroom(client, headers, "Destino")
    apple = _seed_word(session_factory, "APPLE", "manzana")
    book = _seed_word(session_factory, "BOOK", "libro")
    first = _create_word_list(client, headers, origin["id"], "Frutas", [apple])
    second = _create_word_list(client, headers, origin["id"], "Lectura", [book])

    response = client.post(
        f"/api/classrooms/{target['id']}/lists",
        headers=headers,
        json={"word_list_ids": [first["id"], second["id"]]},
    )
    listed = client.get(f"/api/classrooms/{target['id']}/lists", headers=headers)

    assert response.status_code == 201
    assert [item["id"] for item in response.json()] == [first["id"], second["id"]]
    assert all(item["word_count"] == 1 for item in response.json())
    assert all(item["assigned_at"] for item in response.json())
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [first["id"], second["id"]]

    with session_factory() as db:
        assignments = db.execute(
            select(classroom_word_lists.c.word_list_id).where(
                classroom_word_lists.c.classroom_id == target["id"]
            )
        ).scalars().all()
        legacy = db.get(WordList, first["id"])
        assert set(assignments) == {first["id"], second["id"]}
        assert legacy is not None
        assert legacy.classroom_id == origin["id"]


def test_creating_word_list_backfills_assignment(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    classroom = _create_classroom(client, headers, "Inicial")
    apple = _seed_word(session_factory, "APPLE", "manzana")

    created = _create_word_list(client, headers, classroom["id"], "Frutas", [apple])

    with session_factory() as db:
        assignments = db.execute(
            select(classroom_word_lists.c.word_list_id).where(
                classroom_word_lists.c.classroom_id == classroom["id"]
            )
        ).scalars().all()
        assert assignments == [created["id"]]


def test_assignment_deduplicates_ids_and_reports_missing(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    classroom = _create_classroom(client, headers, "Deduplicar")
    apple = _seed_word(session_factory, "APPLE", "manzana")
    created = _create_word_list(client, headers, classroom["id"], "Frutas", [apple])

    duplicated = client.post(
        f"/api/classrooms/{classroom['id']}/lists",
        headers=headers,
        json={"word_list_ids": [created["id"], created["id"]]},
    )
    missing = client.post(
        f"/api/classrooms/{classroom['id']}/lists",
        headers=headers,
        json={"word_list_ids": [999999]},
    )
    empty = client.post(
        f"/api/classrooms/{classroom['id']}/lists",
        headers=headers,
        json={"word_list_ids": []},
    )

    assert duplicated.status_code == 201
    assert [item["id"] for item in duplicated.json()] == [created["id"]]
    assert missing.status_code == 404
    assert empty.status_code == 422


def test_teacher_cannot_assign_foreign_word_list(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    owner = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    other = _auth_headers(
        client, OTHER_TEACHER_EMAIL, "teacher", admin_auth=admin_headers
    )
    owner_classroom = _create_classroom(client, owner, "Propia")
    other_classroom = _create_classroom(client, other, "Ajena")
    apple = _seed_word(session_factory, "APPLE", "manzana")
    foreign = _create_word_list(client, other, other_classroom["id"], "Ajena", [apple])

    response = client.post(
        f"/api/classrooms/{owner_classroom['id']}/lists",
        headers=owner,
        json={"word_list_ids": [foreign["id"]]},
    )

    assert response.status_code == 404


def test_student_cannot_assign_or_unassign(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    teacher = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    student = _auth_headers(client, STUDENT_EMAIL)
    classroom = _create_classroom(client, teacher, "Protegida")
    apple = _seed_word(session_factory, "APPLE", "manzana")
    created = _create_word_list(client, teacher, classroom["id"], "Frutas", [apple])

    assigned = client.post(
        f"/api/classrooms/{classroom['id']}/lists",
        headers=student,
        json={"word_list_ids": [created["id"]]},
    )
    removed = client.delete(
        f"/api/classrooms/{classroom['id']}/lists/{created['id']}",
        headers=student,
    )

    assert assigned.status_code == 403
    assert removed.status_code == 403


def test_other_teacher_cannot_manage_or_list_foreign_assignments(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    owner = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    other = _auth_headers(
        client, OTHER_TEACHER_EMAIL, "teacher", admin_auth=admin_headers
    )
    classroom = _create_classroom(client, owner, "Privada")
    apple = _seed_word(session_factory, "APPLE", "manzana")
    created = _create_word_list(client, owner, classroom["id"], "Frutas", [apple])

    listed = client.get(f"/api/classrooms/{classroom['id']}/lists", headers=other)
    assigned = client.post(
        f"/api/classrooms/{classroom['id']}/lists",
        headers=other,
        json={"word_list_ids": [created["id"]]},
    )
    removed = client.delete(
        f"/api/classrooms/{classroom['id']}/lists/{created['id']}",
        headers=other,
    )

    assert listed.status_code == 404
    assert assigned.status_code == 404
    assert removed.status_code == 404


def test_enrolled_student_sees_assigned_lists_and_can_open_detail(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    teacher = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    student = _auth_headers(client, STUDENT_EMAIL)
    origin = _create_classroom(client, teacher, "Origen")
    target = _create_classroom(client, teacher, "Matriculada")
    apple = _seed_word(session_factory, "APPLE", "manzana")
    created = _create_word_list(client, teacher, origin["id"], "Frutas", [apple])
    assert client.post(
        f"/api/classrooms/{target['id']}/lists",
        headers=teacher,
        json={"word_list_ids": [created["id"]]},
    ).status_code == 201
    assert client.post(
        "/api/classrooms/join",
        headers=student,
        json={"join_code": target["join_code"]},
    ).status_code == 200

    listed = client.get(f"/api/classrooms/{target['id']}/lists", headers=student)
    detail = client.get(f"/api/word-lists/{created['id']}", headers=student)

    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [created["id"]]
    assert detail.status_code == 200
    assert detail.json()["words"][0]["word"] == "APPLE"


def test_student_outside_classroom_cannot_see_assignments(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    teacher = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    outsider = _auth_headers(client, OUTSIDER_EMAIL)
    classroom = _create_classroom(client, teacher, "Cerrada")
    apple = _seed_word(session_factory, "APPLE", "manzana")
    _create_word_list(client, teacher, classroom["id"], "Frutas", [apple])

    response = client.get(f"/api/classrooms/{classroom['id']}/lists", headers=outsider)

    assert response.status_code == 404


def test_unassign_keeps_word_list_and_other_assignments(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    teacher = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    origin = _create_classroom(client, teacher, "Origen")
    target = _create_classroom(client, teacher, "Destino")
    apple = _seed_word(session_factory, "APPLE", "manzana")
    created = _create_word_list(client, teacher, origin["id"], "Frutas", [apple])
    assert client.post(
        f"/api/classrooms/{target['id']}/lists",
        headers=teacher,
        json={"word_list_ids": [created["id"]]},
    ).status_code == 201

    response = client.delete(
        f"/api/classrooms/{target['id']}/lists/{created['id']}",
        headers=teacher,
    )
    target_lists = client.get(f"/api/classrooms/{target['id']}/lists", headers=teacher)
    origin_lists = client.get(f"/api/classrooms/{origin['id']}/lists", headers=teacher)

    assert response.status_code == 204
    assert target_lists.json() == []
    assert [item["id"] for item in origin_lists.json()] == [created["id"]]

    with session_factory() as db:
        stored = db.get(WordList, created["id"])
        words = db.execute(
            select(word_list_words.c.word_id).where(
                word_list_words.c.word_list_id == created["id"]
            )
        ).all()
        assert stored is not None
        assert len(words) == 1


def test_unassign_unknown_list_returns_404(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    teacher = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    classroom = _create_classroom(client, teacher, "Sin lista")

    response = client.delete(
        f"/api/classrooms/{classroom['id']}/lists/999999",
        headers=teacher,
    )

    assert response.status_code == 404


def test_admin_cannot_manage_classroom_assignments(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    teacher = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    classroom = _create_classroom(client, teacher, "Global")
    apple = _seed_word(session_factory, "APPLE", "manzana")
    created = _create_word_list(client, teacher, classroom["id"], "Frutas", [apple])

    removed = client.delete(
        f"/api/classrooms/{classroom['id']}/lists/{created['id']}",
        headers=admin_headers,
    )
    assigned = client.post(
        f"/api/classrooms/{classroom['id']}/lists",
        headers=admin_headers,
        json={"word_list_ids": [created["id"]]},
    )

    assert removed.status_code == 403
    assert assigned.status_code == 403


def test_available_lists_endpoint_returns_own_lists_only(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    teacher = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    other = _auth_headers(
        client, OTHER_TEACHER_EMAIL, "teacher", admin_auth=admin_headers
    )
    own_classroom = _create_classroom(client, teacher, "Propias")
    other_classroom = _create_classroom(client, other, "Ajenas")
    apple = _seed_word(session_factory, "APPLE", "manzana")
    own = _create_word_list(client, teacher, own_classroom["id"], "Propia", [apple])
    _create_word_list(client, other, other_classroom["id"], "Ajena", [apple])

    teacher_response = client.get("/api/word-lists", headers=teacher)
    admin_response = client.get("/api/word-lists", headers=admin_headers)

    assert teacher_response.status_code == 200
    assert [item["id"] for item in teacher_response.json()] == [own["id"]]
    assert teacher_response.json()[0]["word_count"] == 1
    assert admin_response.status_code == 403


def test_teacher_patch_updates_shared_word_hint_and_example(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    classroom = _create_classroom(client, headers, "Colores")
    gray = _seed_word(session_factory, "GRAY", "gris")
    first = _create_word_list(client, headers, classroom["id"], "Primera", [gray])
    second = _create_word_list(client, headers, classroom["id"], "Segunda", [gray])

    patched = client.patch(
        f"/api/classrooms/{classroom['id']}/word-lists/{second['id']}",
        headers=headers,
        json={
            "words": [
                {
                    "word": "gray",
                    "translation": "gris",
                    "level": "A1",
                    "theme": "Daily life",
                    "definition_en": "A color between black and white.",
                    "synonym_hint": "ash",
                    "example": "The sky is gray today.",
                    "is_power": False,
                }
            ]
        },
    )

    assert patched.status_code == 200
    body = patched.json()
    assert body["words"][0]["definition_en"] == "A color between black and white."
    assert body["words"][0]["synonym_hint"] == "ash"
    assert body["words"][0]["example"] == "The sky is gray today."

    first_detail = client.get(f"/api/word-lists/{first['id']}", headers=headers)
    assert first_detail.status_code == 200
    assert first_detail.json()["words"][0]["synonym_hint"] == "ash"


def test_assignment_endpoints_require_auth(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = test_env

    assert client.get("/api/classrooms/1/lists").status_code == 401
    assert client.post(
        "/api/classrooms/1/lists",
        json={"word_list_ids": [1]},
    ).status_code == 401
    assert client.delete("/api/classrooms/1/lists/1").status_code == 401


def test_teacher_deletes_own_word_list_and_removes_assignments(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    teacher = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    origin = _create_classroom(client, teacher, "Origen")
    target = _create_classroom(client, teacher, "Destino")
    apple = _seed_word(session_factory, "APPLE", "manzana")
    created = _create_word_list(client, teacher, origin["id"], "Frutas", [apple])
    assert client.post(
        f"/api/classrooms/{target['id']}/lists",
        headers=teacher,
        json={"word_list_ids": [created["id"]]},
    ).status_code == 201

    response = client.delete(
        f"/api/classrooms/{target['id']}/word-lists/{created['id']}",
        headers=teacher,
    )
    listed = client.get("/api/word-lists", headers=teacher)
    detail = client.get(f"/api/word-lists/{created['id']}", headers=teacher)
    target_lists = client.get(f"/api/classrooms/{target['id']}/lists", headers=teacher)

    assert response.status_code == 204
    assert listed.json() == []
    assert detail.status_code == 404
    assert target_lists.json() == []
    with session_factory() as db:
        assert db.get(WordList, created["id"]) is None
        assert db.execute(select(classroom_word_lists)).all() == []


def test_other_teacher_cannot_delete_foreign_word_list(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    owner = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    other = _auth_headers(client, OTHER_TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    classroom = _create_classroom(client, owner, "Propia")
    apple = _seed_word(session_factory, "APPLE", "manzana")
    created = _create_word_list(client, owner, classroom["id"], "Frutas", [apple])

    response = client.delete(
        f"/api/classrooms/{classroom['id']}/word-lists/{created['id']}",
        headers=other,
    )

    assert response.status_code == 404
    with session_factory() as db:
        assert db.get(WordList, created["id"]) is not None


def test_student_cannot_delete_word_list(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    teacher = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    student = _auth_headers(client, STUDENT_EMAIL)
    classroom = _create_classroom(client, teacher, "Aula")
    apple = _seed_word(session_factory, "APPLE", "manzana")
    created = _create_word_list(client, teacher, classroom["id"], "Frutas", [apple])

    response = client.delete(
        f"/api/classrooms/{classroom['id']}/word-lists/{created['id']}",
        headers=student,
    )

    assert response.status_code == 403


def test_word_list_delete_requires_auth(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = test_env
    response = client.delete("/api/classrooms/1/word-lists/1")
    assert response.status_code == 401


def test_delete_word_list_does_not_affect_other_classroom_assignments(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    teacher = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    c1 = _create_classroom(client, teacher, "Aula 1")
    c2 = _create_classroom(client, teacher, "Aula 2")
    apple = _seed_word(session_factory, "APPLE", "manzana")
    book = _seed_word(session_factory, "BOOK", "libro")
    list_a = _create_word_list(client, teacher, c1["id"], "A", [apple])
    list_b = _create_word_list(client, teacher, c1["id"], "B", [book])
    assert client.post(
        f"/api/classrooms/{c2['id']}/lists",
        headers=teacher,
        json={"word_list_ids": [list_a["id"], list_b["id"]]},
    ).status_code == 201

    response = client.delete(
        f"/api/classrooms/{c1['id']}/word-lists/{list_a['id']}",
        headers=teacher,
    )
    c2_lists = client.get(f"/api/classrooms/{c2['id']}/lists", headers=teacher)

    assert response.status_code == 204
    assert [item["id"] for item in c2_lists.json()] == [list_b["id"]]
    with session_factory() as db:
        assert db.get(WordList, list_a["id"]) is None
        assert db.get(WordList, list_b["id"]) is not None


def test_generate_puzzle_for_reassigned_list_in_another_classroom(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    teacher = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    beginner = _create_classroom(client, teacher, "FIRST BEGINNER")
    advanced = _create_classroom(client, teacher, "FIRST ADVANCED")
    unassigned = _create_classroom(client, teacher, "OTRO AULA")
    apple = _seed_word(session_factory, "APPLE", "manzana")
    lemon = _seed_word(session_factory, "LEMON", "limón")
    word_list = _create_word_list(client, teacher, beginner["id"], "Repaso", [apple, lemon])

    assign = client.post(
        f"/api/classrooms/{advanced['id']}/lists",
        headers=teacher,
        json={"word_list_ids": [word_list["id"]]},
    )
    assert assign.status_code == 201
    assert client.delete(
        f"/api/classrooms/{beginner['id']}/lists/{word_list['id']}",
        headers=teacher,
    ).status_code == 204

    forbidden = client.post(
        f"/api/classrooms/{unassigned['id']}/word-lists/{word_list['id']}/puzzles",
        headers=teacher,
    )
    assert forbidden.status_code == 404

    response = client.post(
        f"/api/classrooms/{advanced['id']}/word-lists/{word_list['id']}/puzzles",
        headers=teacher,
    )
    assert response.status_code == 201
    body = response.json()
    assert body["classroom_id"] == advanced["id"]
    assert len(body["clues"]) == 2

    patched = client.patch(
        f"/api/classrooms/{advanced['id']}/word-lists/{word_list['id']}",
        headers=teacher,
        json={"word_ids": [apple]},
    )
    assert patched.status_code == 200

    with session_factory() as db:
        puzzle = db.get(Puzzle, body["id"])
        assert puzzle is not None
        assert puzzle.classroom_id == advanced["id"]
        assert len(puzzle.puzzle_words) == 0
