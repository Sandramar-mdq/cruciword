from __future__ import annotations

import json
from pathlib import Path

from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.orm import Session, sessionmaker

from models import Level, Puzzle, UserPracticeState

PACK_ID = "A1-P01"
PACK_FILE = (
    Path(__file__).resolve().parents[1]
    / "app"
    / "data"
    / "packs"
    / "A1"
    / "pack_01"
    / "block_01_daily_life_and_tech.json"
)


def _auth_headers(
    client: TestClient,
    email: str = "practica@example.com",
) -> dict[str, str]:
    client.post(
        "/api/auth/register",
        json={"username": email, "password": "secreto"},
    )
    token = client.post(
        "/api/auth/login",
        json={"username": email, "password": "secreto"},
    ).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def _seed_puzzle(
    session_factory: sessionmaker[Session],
    *,
    title: str = "Practica",
) -> int:
    with session_factory() as db:
        puzzle = Puzzle(
            title=title,
            theme="Vida Diaria",
            level=Level.A1,
            rows=3,
            cols=3,
        )
        db.add(puzzle)
        db.commit()
        db.refresh(puzzle)
        return int(puzzle.id)


def _pack_mini() -> tuple[str, str, str, str]:
    block = json.loads(PACK_FILE.read_text(encoding="utf-8"))
    mini = block["minis"][0]
    return (
        PACK_ID,
        block["block_id"],
        mini["mini_id"],
        mini["level"],
    )


def test_practice_state_requires_authentication(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = test_env

    assert client.get("/api/users/me/practice").status_code == 401
    assert (
        client.put(
            "/api/users/me/practice",
            json={
                "selection": {"source": "puzzles", "puzzle_id": 1},
                "snapshot": {},
            },
        ).status_code
        == 401
    )


def test_practice_state_starts_empty_and_isolated(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = test_env
    headers = _auth_headers(client)
    _seed_puzzle(session_factory)

    response = client.get("/api/users/me/practice", headers=headers)

    assert response.status_code == 200
    assert response.json() is None


def test_save_and_resume_puzzle_without_losing_local_snapshot(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = test_env
    puzzle_id = _seed_puzzle(session_factory)
    headers = _auth_headers(client)
    snapshot = {
        "letters": {"0:0": "A", "0:1": "P"},
        "hintsByWord": {"1_across": 1},
        "completed": False,
        "activeClueKey": "1_across",
    }

    saved = client.put(
        "/api/users/me/practice",
        headers=headers,
        json={
            "selection": {
                "source": "puzzles",
                "level": "A1",
                "puzzle_id": puzzle_id,
            },
            "snapshot": snapshot,
        },
    )

    assert saved.status_code == 200
    body = saved.json()
    assert body["selection"]["item_key"] == f"puzzle:{puzzle_id}"
    assert body["selection"]["source"] == "puzzles"
    assert body["selection"]["puzzle_id"] == puzzle_id
    assert body["snapshot"] == snapshot
    assert body["updated_at"]

    resumed = client.get("/api/users/me/practice", headers=headers)
    assert resumed.status_code == 200
    assert resumed.json()["selection"]["item_key"] == f"puzzle:{puzzle_id}"
    assert resumed.json()["snapshot"] == snapshot

    with session_factory() as db:
        assert db.scalar(select(func.count()).select_from(UserPracticeState)) == 1


def test_practice_state_is_isolated_per_account(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, session_factory = test_env
    first_puzzle = _seed_puzzle(session_factory, title="Primera")
    second_puzzle = _seed_puzzle(session_factory, title="Segunda")
    first = _auth_headers(client, "primera@example.com")
    second = _auth_headers(client, "segunda@example.com")

    client.put(
        "/api/users/me/practice",
        headers=first,
        json={
            "selection": {"source": "puzzles", "puzzle_id": first_puzzle},
            "snapshot": {"letters": {"0:0": "A"}},
        },
    )

    assert client.get("/api/users/me/practice", headers=second).json() is None

    client.put(
        "/api/users/me/practice",
        headers=second,
        json={
            "selection": {"source": "puzzles", "puzzle_id": second_puzzle},
            "snapshot": {"letters": {"0:0": "B"}},
        },
    )

    resumed = client.get("/api/users/me/practice", headers=first).json()
    assert resumed["selection"]["puzzle_id"] == first_puzzle
    assert resumed["snapshot"] == {"letters": {"0:0": "A"}}


def test_save_pack_mini_and_reject_missing_practice(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = test_env
    headers = _auth_headers(client)
    pack_id, block_id, mini_id, level = _pack_mini()

    saved = client.put(
        "/api/users/me/practice",
        headers=headers,
        json={
            "selection": {
                "source": "packs",
                "level": level,
                "pack_id": pack_id,
                "block_id": block_id,
                "mini_id": mini_id,
            },
            "snapshot": {"letters": {"0:0": "A"}},
        },
    )

    assert saved.status_code == 200
    body = saved.json()
    assert body["selection"]["item_key"] == f"pack:{pack_id}:{block_id}:{mini_id}"
    assert body["selection"]["pack_id"] == pack_id
    assert body["selection"]["mini_id"] == mini_id

    missing = client.put(
        "/api/users/me/practice",
        headers=headers,
        json={
            "selection": {"source": "puzzles", "puzzle_id": 999999},
            "snapshot": {},
        },
    )
    assert missing.status_code == 404
