from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from models import Level, Puzzle, PuzzleDirection, PuzzleWord, UserProgress

TEACHER_EMAIL = "profe-acceso@example.com"
OTHER_TEACHER_EMAIL = "otro-acceso@example.com"
STUDENT_EMAIL = "ana-acceso@example.com"
OUTSIDER_EMAIL = "fuera-acceso@example.com"
PASSWORD = "secreto"


def _login(client: TestClient, email: str) -> dict[str, str]:
    token = client.post(
        "/api/auth/login",
        json={"username": email, "password": PASSWORD},
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _student_headers(client: TestClient, email: str) -> dict[str, str]:
    registered = client.post(
        "/api/auth/register",
        json={"username": email, "password": PASSWORD, "role": "student"},
    )
    assert registered.status_code == 201
    return _login(client, email)


def _teacher_headers(
    client: TestClient,
    email: str,
    admin_headers: dict[str, str],
) -> dict[str, str]:
    created = client.post(
        "/api/admin/users",
        headers=admin_headers,
        json={"username": email, "password": PASSWORD, "role": "teacher"},
    )
    assert created.status_code == 201
    return _login(client, email)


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


def _join(client: TestClient, headers: dict[str, str], join_code: object) -> None:
    response = client.post(
        "/api/classrooms/join",
        headers=headers,
        json={"join_code": join_code},
    )
    assert response.status_code == 200


def _seed_puzzle(
    session_factory: sessionmaker[Session],
    *,
    title: str,
    classroom_id: int | None = None,
    clue_text: str = "A round fruit.",
) -> int:
    with session_factory() as db:
        puzzle = Puzzle(
            title=title,
            theme="Daily life",
            level=Level.A1,
            rows=5,
            cols=5,
            classroom_id=classroom_id,
            puzzle_words=[
                PuzzleWord(
                    answer="APPLE",
                    clue_text=clue_text,
                    static_hint="red fruit",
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


def test_enrolled_student_can_list_and_play_classroom_puzzle(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    teacher = _teacher_headers(client, TEACHER_EMAIL, admin_headers)
    student = _student_headers(client, STUDENT_EMAIL)
    classroom = _create_classroom(client, teacher, "Acceso A1")
    _join(client, student, classroom["join_code"])
    classroom_puzzle = _seed_puzzle(
        session_factory,
        title="Aula A1",
        classroom_id=int(classroom["id"]),
    )
    public_puzzle = _seed_puzzle(session_factory, title="Público A1")
    url = f"/api/puzzles/{classroom_puzzle}"

    public_list = client.get("/api/puzzles")
    listed = client.get(
        "/api/puzzles",
        params={"classroom_id": classroom["id"]},
        headers=student,
    )
    detail = client.get(url, headers=student)
    checked = client.post(f"{url}/check", headers=student, json={"answers": {"1_across": "APPLE"}})
    progress = client.post(
        f"{url}/progress",
        headers=student,
        json={"answers": {"1_across": "APPLE"}, "power_mode_used": False},
    )

    assert public_list.status_code == 200
    assert [item["id"] for item in public_list.json()] == [public_puzzle]
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [classroom_puzzle]
    assert detail.status_code == 200
    assert detail.json()["classroom_id"] == classroom["id"]
    assert checked.status_code == 200
    assert checked.json()["completed"] is True
    assert progress.status_code == 200
    assert progress.json()["completed"] is True
    with session_factory() as db:
        stored = db.scalar(select(UserProgress).where(UserProgress.puzzle_id == classroom_puzzle))
        assert stored is not None


def test_outsider_and_guest_cannot_access_classroom_puzzle(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    teacher = _teacher_headers(client, TEACHER_EMAIL, admin_headers)
    outsider = _student_headers(client, OUTSIDER_EMAIL)
    classroom = _create_classroom(client, teacher, "Privada A1")
    puzzle_id = _seed_puzzle(
        session_factory,
        title="Aula privada",
        classroom_id=int(classroom["id"]),
    )
    url = f"/api/puzzles/{puzzle_id}"
    params = {"classroom_id": classroom["id"]}
    answers = {"answers": {"1_across": "APPLE"}}

    assert client.get("/api/puzzles", params=params, headers=outsider).status_code == 404
    assert client.get(url, headers=outsider).status_code == 404
    assert client.post(f"{url}/check", headers=outsider, json=answers).status_code == 404
    assert (
        client.post(
            f"{url}/progress",
            headers=outsider,
            json={**answers, "power_mode_used": False},
        ).status_code
        == 404
    )

    assert client.get("/api/puzzles", params=params).status_code == 401
    assert client.get(url).status_code == 401
    assert client.post(f"{url}/check", json=answers).status_code == 401


def test_teacher_owner_and_admin_can_access_classroom_puzzle(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    teacher = _teacher_headers(client, TEACHER_EMAIL, admin_headers)
    other_teacher = _teacher_headers(client, OTHER_TEACHER_EMAIL, admin_headers)
    classroom = _create_classroom(client, teacher, "Propia A1")
    puzzle_id = _seed_puzzle(
        session_factory,
        title="Aula propia",
        classroom_id=int(classroom["id"]),
    )
    url = f"/api/puzzles/{puzzle_id}"

    owner = client.get(url, headers=teacher)
    foreign = client.get(url, headers=other_teacher)
    admin = client.get(url, headers=admin_headers)

    assert owner.status_code == 200
    assert foreign.status_code == 404
    assert admin.status_code == 200
    assert admin.json()["classroom_id"] == classroom["id"]


def test_public_puzzle_stays_open_without_session(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = test_env
    puzzle_id = _seed_puzzle(session_factory, title="Público abierto")
    url = f"/api/puzzles/{puzzle_id}"

    detail = client.get(url)
    checked = client.post(
        f"{url}/check",
        json={"answers": {"1_across": "APPLE"}},
    )

    assert detail.status_code == 200
    assert detail.json()["classroom_id"] is None
    assert checked.status_code == 200
    assert checked.json()["completed"] is True


def test_home_preview_ignores_classroom_puzzles(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    teacher = _teacher_headers(client, TEACHER_EMAIL, admin_headers)
    classroom = _create_classroom(client, teacher, "Portada privada")
    _seed_puzzle(
        session_factory,
        title="Aula en portada",
        classroom_id=int(classroom["id"]),
        clue_text="PISTA PRIVADA DEL AULA",
    )

    html = client.get("/").text

    assert "PISTA PRIVADA DEL AULA" not in html
