from __future__ import annotations

from datetime import datetime, timezone

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError
from sqlalchemy.orm import Session, sessionmaker

from app.schemas.classroom import ClassroomProgressResponse
from models import Level, Puzzle, PuzzleDirection, PuzzleWord, Word

TEACHER_EMAIL = "profe-progreso@example.com"
OTHER_TEACHER_EMAIL = "otra-progreso@example.com"
STUDENT_EMAIL = "ana-progreso@example.com"
SECOND_STUDENT_EMAIL = "luis-progreso@example.com"
OUTSIDER_EMAIL = "fuera-progreso@example.com"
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


def _seed_puzzle(
    session_factory: sessionmaker[Session],
    title: str,
    classroom_id: int,
) -> int:
    with session_factory() as db:
        puzzle = Puzzle(
            title=title,
            theme="Día Soleado",
            level=Level.A1,
            rows=5,
            cols=5,
            classroom_id=classroom_id,
            puzzle_words=[
                PuzzleWord(
                    answer="APPLE",
                    clue_text="Fruit",
                    static_hint="A red fruit",
                    audio_url=None,
                    number=1,
                    direction=PuzzleDirection.ACROSS,
                    row=0,
                    col=0,
                )
            ],
        )
        db.add(puzzle)
        db.commit()
        db.refresh(puzzle)
        return int(puzzle.id)


def _seed_word(session_factory: sessionmaker[Session]) -> int:
    with session_factory() as db:
        word = Word(
            word="APPLE",
            translation="manzana",
            level=Level.A1,
            theme="Daily life",
            definition_en="A round fruit that grows on a tree.",
        )
        db.add(word)
        db.commit()
        db.refresh(word)
        return int(word.id)


def _join(client: TestClient, headers: dict[str, str], code: object) -> None:
    response = client.post(
        "/api/classrooms/join",
        headers=headers,
        json={"join_code": code},
    )
    assert response.status_code == 200


def _assign_list(
    client: TestClient,
    headers: dict[str, str],
    classroom_id: object,
    word_id: int,
) -> None:
    response = client.post(
        f"/api/classrooms/{classroom_id}/word-lists",
        headers=headers,
        json={"name": "Frutas", "word_ids": [word_id]},
    )
    assert response.status_code == 201


def test_owner_gets_non_punitive_aggregates(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    teacher = _auth_headers(
        client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers
    )
    first_student = _auth_headers(client, STUDENT_EMAIL)
    second_student = _auth_headers(client, SECOND_STUDENT_EMAIL)
    classroom = _create_classroom(client, teacher, "Progreso A1")
    puzzle_one = _seed_puzzle(session_factory, "Frutas A1", int(classroom["id"]))
    puzzle_two = _seed_puzzle(session_factory, "Lectura A1", int(classroom["id"]))
    word_id = _seed_word(session_factory)
    _assign_list(client, teacher, classroom["id"], word_id)
    _join(client, first_student, classroom["join_code"])
    _join(client, second_student, classroom["join_code"])

    completed = client.post(
        f"/api/puzzles/{puzzle_one}/progress",
        headers=first_student,
        json={"answers": {"1_across": "APPLE"}, "power_mode_used": False, "hints_used": 0},
    )
    pending = client.post(
        f"/api/puzzles/{puzzle_one}/progress",
        headers=second_student,
        json={"answers": {"1_across": "PEAR"}, "power_mode_used": False, "hints_used": 0},
    )
    retention = client.post(
        f"/api/puzzles/{puzzle_one}/retention",
        headers=first_student,
        json={"answers": {"1_across": "APPLE"}},
    )
    response = client.get(f"/api/classrooms/{classroom['id']}/progress", headers=teacher)
    body = response.json()

    assert completed.status_code == 200
    assert completed.json()["completed"] is True
    assert pending.status_code == 200
    assert retention.status_code == 200
    assert response.status_code == 200
    assert body["classroom_id"] == classroom["id"]
    assert body["students_enrolled"] == 2
    assert body["students_with_progress"] == 2
    assert body["puzzles_available"] == 2
    assert body["puzzles_completed"] == 1
    assert body["completion_percent"] == 25.0
    assert body["average_best_score"] == 0.5
    assert body["retention_completed"] == 1
    assert body["average_retention_score"] == 1.0
    assert body["word_lists_assigned"] == 1
    assert body["last_activity_at"] is not None
    assert body["generated_at"] is not None
    assert puzzle_two > 0
    for individual in ("students", "username", "user_id", "ranking", "leaderboard"):
        assert individual not in body


def test_admin_gets_progress_for_foreign_classroom(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    teacher = _auth_headers(
        client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers
    )
    classroom = _create_classroom(client, teacher, "Global")

    response = client.get(
        f"/api/classrooms/{classroom['id']}/progress",
        headers=admin_headers,
    )

    assert response.status_code == 200
    assert response.json()["classroom_id"] == classroom["id"]
    assert response.json()["students_enrolled"] == 0


def test_other_teacher_and_student_cannot_see_group_progress(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    teacher = _auth_headers(
        client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers
    )
    other = _auth_headers(
        client, OTHER_TEACHER_EMAIL, "teacher", admin_auth=admin_headers
    )
    student = _auth_headers(client, STUDENT_EMAIL)
    classroom = _create_classroom(client, teacher, "Privada")
    path = f"/api/classrooms/{classroom['id']}/progress"

    foreign = client.get(path, headers=other)
    as_student = client.get(path, headers=student)
    anonymous = client.get(path)

    assert foreign.status_code == 404
    assert as_student.status_code == 403
    assert anonymous.status_code == 401


def test_empty_classroom_returns_zero_values(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    teacher = _auth_headers(
        client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers
    )
    classroom = _create_classroom(client, teacher, "Sin datos")

    response = client.get(f"/api/classrooms/{classroom['id']}/progress", headers=teacher)
    body = response.json()

    assert response.status_code == 200
    assert body["students_enrolled"] == 0
    assert body["students_with_progress"] == 0
    assert body["puzzles_available"] == 0
    assert body["puzzles_completed"] == 0
    assert body["completion_percent"] == 0.0
    assert body["average_best_score"] == 0.0
    assert body["retention_completed"] == 0
    assert body["average_retention_score"] == 0.0
    assert body["word_lists_assigned"] == 0
    assert body["last_activity_at"] is None


def test_progress_ignores_other_classrooms_and_unenrolled_students(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    teacher = _auth_headers(
        client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers
    )
    enrolled = _auth_headers(client, STUDENT_EMAIL)
    outsider = _auth_headers(client, OUTSIDER_EMAIL)
    classroom = _create_classroom(client, teacher, "Observada")
    other_classroom = _create_classroom(client, teacher, "Otra")
    own_puzzle = _seed_puzzle(session_factory, "Observada A1", int(classroom["id"]))
    foreign_puzzle = _seed_puzzle(
        session_factory, "Otra A1", int(other_classroom["id"])
    )
    _join(client, enrolled, classroom["join_code"])

    client.post(
        f"/api/puzzles/{own_puzzle}/progress",
        headers=enrolled,
        json={"answers": {"1_across": "APPLE"}, "power_mode_used": False, "hints_used": 0},
    )
    outsider_progress = client.post(
        f"/api/puzzles/{own_puzzle}/progress",
        headers=outsider,
        json={"answers": {"1_across": "APPLE"}, "power_mode_used": False, "hints_used": 0},
    )
    foreign_progress = client.post(
        f"/api/puzzles/{foreign_puzzle}/progress",
        headers=enrolled,
        json={"answers": {"1_across": "APPLE"}, "power_mode_used": False, "hints_used": 0},
    )
    response = client.get(f"/api/classrooms/{classroom['id']}/progress", headers=teacher)

    assert outsider_progress.status_code == 404
    assert foreign_progress.status_code == 404
    assert response.status_code == 200
    assert response.json()["students_enrolled"] == 1
    assert response.json()["students_with_progress"] == 1
    assert response.json()["puzzles_completed"] == 1
    assert response.json()["completion_percent"] == 100.0


def test_progress_contract_rejects_punitive_range() -> None:
    moment = datetime(2026, 1, 1, tzinfo=timezone.utc)
    payload = {
        "classroom_id": 1,
        "students_enrolled": 2,
        "students_with_progress": 1,
        "puzzles_available": 2,
        "puzzles_completed": 1,
        "completion_percent": 25.0,
        "average_best_score": 2.5,
        "retention_completed": 0,
        "average_retention_score": 0.0,
        "word_lists_assigned": 1,
        "last_activity_at": moment,
        "generated_at": moment,
    }

    assert ClassroomProgressResponse(**payload).completion_percent == 25.0
    with pytest.raises(ValidationError):
        ClassroomProgressResponse(**{**payload, "completion_percent": 101})
