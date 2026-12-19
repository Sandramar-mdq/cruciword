from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload, sessionmaker

from app.db.seed import seed
from models import Level, Puzzle, PuzzleDirection, PuzzleWord, UserProgress, Word


def _puzzle_words() -> list[PuzzleWord]:
    return [
        PuzzleWord(
            answer="APPLE",
            clue_text="Fruit",
            static_hint="A red fruit",
            audio_url=None,
            number=1,
            direction=PuzzleDirection.ACROSS,
            row=0,
            col=0,
        ),
        PuzzleWord(
            answer="PIANO",
            clue_text="Instrument",
            static_hint=None,
            audio_url=None,
            number=2,
            direction=PuzzleDirection.DOWN,
            row=0,
            col=2,
        ),
    ]


def _seed_puzzle(
    session_factory: sessionmaker[Session],
    *,
    title: str = "Frutas",
    level: Level = Level.A1,
    classroom_id: int | None = None,
    words: list[PuzzleWord] | None = None,
    rows: int = 5,
    cols: int = 5,
) -> int:
    with session_factory() as db:
        puzzle = Puzzle(
            title=title,
            theme="Día Soleado",
            level=level,
            rows=rows,
            cols=cols,
            classroom_id=classroom_id,
            puzzle_words=words or _puzzle_words(),
        )
        db.add(puzzle)
        db.commit()
        db.refresh(puzzle)
        return int(puzzle.id)


def _auth_headers(client: TestClient) -> dict[str, str]:
    client.post(
        "/api/auth/register",
        json={"username": "ana@example.com", "password": "secreto"},
    )
    token = client.post(
        "/api/auth/login",
        json={"username": "ana@example.com", "password": "secreto"},
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_list_puzzles(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = test_env
    puzzle_id = _seed_puzzle(session_factory)

    response = client.get("/api/puzzles")

    assert response.status_code == 200
    assert response.json() == [
        {
            "id": puzzle_id,
            "title": "Frutas",
            "theme": "Día Soleado",
            "cefr_level": "A1",
            "classroom_id": None,
        }
    ]


def test_list_puzzles_filters_by_level(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = test_env
    _seed_puzzle(session_factory, title="General")
    _seed_puzzle(session_factory, title="Grupo B1", level=Level.B1)

    response = client.get("/api/puzzles", params={"cefr_level": "B1"})

    assert response.status_code == 200
    assert [item["title"] for item in response.json()] == ["Grupo B1"]


def test_puzzle_detail_hides_answers(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = test_env
    puzzle_id = _seed_puzzle(session_factory)

    response = client.get(f"/api/puzzles/{puzzle_id}")
    body = response.json()

    assert response.status_code == 200
    assert body["grid_size"] == {"rows": 5, "cols": 5}
    assert len(body["blocked_cells"]) == 16
    assert [0, 0] not in body["blocked_cells"]
    assert [1, 0] in body["blocked_cells"]
    assert len(body["clues"]) == 2
    assert body["clues"][0]["static_hint"] == "A red fruit"
    assert all("answer" not in clue for clue in body["clues"])
    assert "solutions" not in body


def test_puzzle_detail_exposes_linked_synonym_without_answer(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = test_env
    word = Word(
        word="APPLE",
        translation="manzana",
        level=Level.A1,
        theme="Daily life",
        definition_en="A round fruit that grows on a tree.",
        synonym_hint="red fruit",
    )
    puzzle_id = _seed_puzzle(
        session_factory,
        words=[
            PuzzleWord(
                word=word,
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

    response = client.get(f"/api/puzzles/{puzzle_id}")
    body = response.json()

    assert response.status_code == 200
    assert body["clues"][0]["synonym_hint"] == "red fruit"
    assert all("answer" not in clue for clue in body["clues"])
    assert "solutions" not in body


def test_puzzle_detail_exposes_linked_example(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = test_env
    word = Word(
        word="CONFIDENT",
        translation="seguro de sí",
        level=Level.B2,
        theme="Work",
        definition_en="Feeling sure about something.",
        synonym_hint="sure",
        example="She feels confident about the exam.",
    )
    puzzle_id = _seed_puzzle(
        session_factory,
        title="Confianza",
        level=Level.B2,
        rows=10,
        cols=10,
        words=[
            PuzzleWord(
                word=word,
                answer="CONFIDENT",
                clue_text="Feeling sure about something.",
                static_hint="sure",
                audio_url=None,
                number=1,
                direction=PuzzleDirection.ACROSS,
                row=0,
                col=0,
            )
        ],
    )

    response = client.get(f"/api/puzzles/{puzzle_id}")
    body = response.json()

    assert response.status_code == 200
    assert body["clues"][0]["example"] == "She feels confident about the exam."
    assert all("answer" not in clue for clue in body["clues"])


def test_seeded_b2_puzzle_payload_includes_examples(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = test_env
    with session_factory() as db:
        seed(db)

    summaries = client.get("/api/puzzles").json()
    target = next(
        item for item in summaries if item["title"] == "Oportunidades y confianza"
    )
    response = client.get(f"/api/puzzles/{target['id']}")
    body = response.json()

    assert response.status_code == 200
    assert len(body["clues"]) == 3
    assert all(clue["example"] and clue["example"].strip() for clue in body["clues"])

    with session_factory() as db:
        puzzle = db.scalar(
            select(Puzzle)
            .options(selectinload(Puzzle.puzzle_words))
            .where(Puzzle.id == target["id"])
        )
        assert puzzle is not None
        assert all(item.word_id is not None for item in puzzle.puzzle_words)


def test_puzzle_detail_missing_returns_404(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = test_env

    response = client.get("/api/puzzles/999")

    assert response.status_code == 404


def test_progress_requires_auth(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = test_env
    puzzle_id = _seed_puzzle(session_factory)

    response = client.post(
        f"/api/puzzles/{puzzle_id}/progress",
        json={
            "answers": {"1_across": "APPLE", "2_down": "PIANO"},
            "power_mode_used": False,
            "hints_used": 1,
        },
    )

    assert response.status_code == 401


def test_progress_normal_mode_persists(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = test_env
    headers = _auth_headers(client)
    puzzle_id = _seed_puzzle(session_factory)

    response = client.post(
        f"/api/puzzles/{puzzle_id}/progress",
        headers=headers,
        json={
            "answers": {"1_across": "APPLE", "2_down": "PIANO"},
            "power_mode_used": False,
            "hints_used": 1,
        },
    )
    body = response.json()

    assert response.status_code == 200
    assert body["completed"] is True
    assert body["power_badge_earned"] is False

    with session_factory() as db:
        progress = db.scalar(
            select(UserProgress).where(UserProgress.puzzle_id == puzzle_id)
        )
        assert progress is not None
        assert progress.score == 2
        assert progress.hints_used == 1
        assert progress.power_badge_earned is False


def test_progress_power_mode_earns_badge(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = test_env
    headers = _auth_headers(client)
    puzzle_id = _seed_puzzle(session_factory)

    response = client.post(
        f"/api/puzzles/{puzzle_id}/progress",
        headers=headers,
        json={
            "answers": {"1_across": "APPLE", "2_down": "PIANO"},
            "power_mode_used": True,
            "hints_used": 0,
        },
    )

    assert response.status_code == 200
    assert response.json()["power_badge_earned"] is True

    with session_factory() as db:
        progress = db.scalar(
            select(UserProgress).where(UserProgress.puzzle_id == puzzle_id)
        )
        assert progress is not None
        assert progress.power_badge_earned is True


def test_progress_with_wrong_answers_is_encouraging(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = test_env
    headers = _auth_headers(client)
    puzzle_id = _seed_puzzle(session_factory)

    response = client.post(
        f"/api/puzzles/{puzzle_id}/progress",
        headers=headers,
        json={
            "answers": {"1_across": "APPLE", "2_down": "WRONG"},
            "power_mode_used": False,
        },
    )
    body = response.json()

    assert response.status_code == 200
    assert body["completed"] is False
    assert body["incorrect_words"] == ["2_down"]
    assert "sin prisa" in body["message"]


def test_puzzle_detail_exposes_placements_without_answers(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = test_env
    puzzle_id = _seed_puzzle(
        session_factory,
        title="Primeras palabras",
    )

    body = client.get(f"/api/puzzles/{puzzle_id}").json()

    assert len(body["placements"]) == 2
    assert {item["direction"] for item in body["placements"]} == {"across", "down"}
    assert all("answer" not in item for item in body["clues"])
    assert "solutions" not in body


def test_check_is_open_and_does_not_persist(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = test_env
    puzzle_id = _seed_puzzle(session_factory)

    response = client.post(
        f"/api/puzzles/{puzzle_id}/check",
        json={"answers": {"1_across": "APXLE", "2_down": "PIANO"}},
    )
    body = response.json()

    assert response.status_code == 200
    assert body["letters"]["1_across"] == [True, True, False, True, True]
    assert body["incorrect_words"] == ["1_across"]
    with session_factory() as db:
        assert db.scalar(select(UserProgress)) is None


def test_progress_keeps_personal_best_and_completion(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = test_env
    headers = _auth_headers(client)
    puzzle_id = _seed_puzzle(session_factory)
    url = f"/api/puzzles/{puzzle_id}/progress"
    complete = {"answers": {"1_across": "APPLE", "2_down": "PIANO"}}

    first = client.post(url, headers=headers, json={**complete, "power_mode_used": False})
    second = client.post(
        url,
        headers=headers,
        json={
            "answers": {"1_across": "APPLE", "2_down": "WRONG"},
            "power_mode_used": False,
        },
    )

    assert first.json()["improved"] is True
    assert second.json()["best_score"] == 2
    with session_factory() as db:
        progress = db.scalar(select(UserProgress))
        assert progress is not None
        assert progress.score == 2
        assert progress.is_completed is True
