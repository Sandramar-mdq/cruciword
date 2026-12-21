from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy.orm import Session, sessionmaker

PASSWORD = "secreto"


def _register_and_login(client: TestClient, email: str) -> dict[str, str]:
    reg = client.post("/api/auth/register", json={"username": email, "password": PASSWORD, "role": "student"})
    assert reg.status_code == 201
    token = client.post("/api/auth/login", json={"username": email, "password": PASSWORD}).json()["access_token"]
    return {"Authorization": f"Bearer {token}"}


def test_admin_can_list_filter_edit_and_delete_users(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    created = client.post(
        "/api/admin/users",
        headers=admin_headers,
        json={"username": "alumno-admin@example.com", "password": PASSWORD, "role": "student"},
    )
    assert created.status_code == 201
    user_id = created.json()["id"]

    listed = client.get("/api/admin/users?role=student", headers=admin_headers)
    assert listed.status_code == 200
    assert any(u["id"] == user_id for u in listed.json())

    patched = client.patch(
        f"/api/admin/users/{user_id}",
        headers=admin_headers,
        json={"role": "teacher", "username": "profe-editado@example.com"},
    )
    assert patched.status_code == 200
    assert patched.json()["role"] == "teacher"
    assert patched.json()["username"] == "profe-editado@example.com"

    deleted = client.delete(f"/api/admin/users/{user_id}", headers=admin_headers)
    assert deleted.status_code == 204

    listed_after = client.get("/api/admin/users?role=teacher", headers=admin_headers)
    assert all(u["id"] != user_id for u in listed_after.json())


def test_admin_global_word_lists_crud_and_metrics(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env

    created = client.post(
        "/api/admin/word-lists",
        headers=admin_headers,
        json={
            "name": "Global A1",
            "description": "Lista global",
            "words": [
                {
                    "word": "apple",
                    "translation": "manzana",
                    "level": "A1",
                    "theme": "Food",
                    "definition_en": "A fruit.",
                    "synonym_hint": None,
                    "is_power": False,
                }
            ],
        },
    )
    assert created.status_code == 201
    body = created.json()
    assert body["classroom_id"] is None
    list_id = body["id"]

    listed = client.get("/api/admin/word-lists", headers=admin_headers)
    assert listed.status_code == 200
    assert any(item["id"] == list_id for item in listed.json())

    patched = client.patch(
        f"/api/admin/word-lists/{list_id}",
        headers=admin_headers,
        json={"name": "Global A1 editada"},
    )
    assert patched.status_code == 200
    assert patched.json()["name"] == "Global A1 editada"

    metrics = client.get("/api/admin/metrics", headers=admin_headers)
    assert metrics.status_code == 200
    m = metrics.json()
    assert m["total_users"] >= 1
    assert m["word_lists"] >= 1
    assert "puzzle_completions" in m

    deleted = client.delete(f"/api/admin/word-lists/{list_id}", headers=admin_headers)
    assert deleted.status_code == 204


def test_admin_patch_updates_shared_word_hint_and_example(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    original = {
        "word": "gray",
        "translation": "gris",
        "level": "A1",
        "theme": "Colors",
        "definition_en": "A color between black and white.",
        "synonym_hint": None,
        "example": None,
        "is_power": False,
    }
    first = client.post(
        "/api/admin/word-lists",
        headers=admin_headers,
        json={"name": "Global compartida 1", "words": [dict(original)]},
    )
    assert first.status_code == 201
    second = client.post(
        "/api/admin/word-lists",
        headers=admin_headers,
        json={"name": "Global compartida 2", "words": [dict(original)]},
    )
    assert second.status_code == 201

    updated = dict(original)
    updated["definition_en"] = "Color of clouds on a rainy day."
    updated["synonym_hint"] = "ash"
    updated["example"] = "The sky is gray today."
    patched = client.patch(
        f"/api/admin/word-lists/{second.json()['id']}",
        headers=admin_headers,
        json={"words": [updated]},
    )

    assert patched.status_code == 200
    body = patched.json()
    assert body["words"][0]["definition_en"] == "Color of clouds on a rainy day."
    assert body["words"][0]["synonym_hint"] == "ash"
    assert body["words"][0]["example"] == "The sky is gray today."

    first_detail = client.get(
        f"/api/admin/word-lists/{first.json()['id']}",
        headers=admin_headers,
    )
    assert first_detail.status_code == 200
    assert first_detail.json()["words"][0]["synonym_hint"] == "ash"


def test_non_admin_cannot_use_admin_endpoints(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = test_env
    headers = _register_and_login(client, "noadmin@example.com")
    assert client.get("/api/admin/users", headers=headers).status_code == 403
    assert client.get("/api/admin/metrics", headers=headers).status_code == 403
    assert client.post("/api/admin/teacher-codes", headers=headers).status_code == 403


def test_admin_patch_global_list_resyncs_existing_puzzle(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    words = [
        {
            "word": "apple",
            "translation": "manzana",
            "level": "A1",
            "theme": "Food",
            "definition_en": "A red fruit.",
            "synonym_hint": None,
            "example": None,
            "is_power": False,
        },
        {
            "word": "book",
            "translation": "libro",
            "level": "A1",
            "theme": "School",
            "definition_en": "Something you read.",
            "synonym_hint": None,
            "example": None,
            "is_power": False,
        },
        {
            "word": "piano",
            "translation": "piano",
            "level": "A1",
            "theme": "Music",
            "definition_en": "A musical instrument.",
            "synonym_hint": None,
            "example": None,
            "is_power": False,
        },
        {
            "word": "water",
            "translation": "agua",
            "level": "A1",
            "theme": "Nature",
            "definition_en": "A clear liquid.",
            "synonym_hint": None,
            "example": None,
            "is_power": False,
        },
        {
            "word": "cat",
            "translation": "gato",
            "level": "A1",
            "theme": "Animals",
            "definition_en": "A small animal.",
            "synonym_hint": None,
            "example": None,
            "is_power": False,
        },
        {
            "word": "hand",
            "translation": "mano",
            "level": "A1",
            "theme": "Body",
            "definition_en": "Part of the arm.",
            "synonym_hint": None,
            "example": None,
            "is_power": False,
        },
        {
            "word": "bread",
            "translation": "pan",
            "level": "A1",
            "theme": "Food",
            "definition_en": "A baked food.",
            "synonym_hint": None,
            "example": None,
            "is_power": False,
        },
        {
            "word": "cup",
            "translation": "taza",
            "level": "A1",
            "theme": "Home",
            "definition_en": "A small container.",
            "synonym_hint": None,
            "example": None,
            "is_power": False,
        },
    ]
    created = client.post(
        "/api/admin/word-lists",
        headers=admin_headers,
        json={"name": "colores 2", "words": words},
    )
    assert created.status_code == 201
    list_id = created.json()["id"]

    puzzle = client.post(f"/api/word-lists/global/{list_id}/puzzles")
    assert puzzle.status_code == 201

    updated_words = [dict(word) for word in words]
    updated_words[0]["definition_en"] = "A sweet red fruit."
    updated_words[0]["synonym_hint"] = "red fruit"
    updated_words[0]["example"] = "I eat an apple every day."
    patch_payload = {"name": "colores bis", "words": updated_words}

    patched = client.patch(
        f"/api/admin/word-lists/{list_id}",
        headers=admin_headers,
        json=patch_payload,
    )
    assert patched.status_code == 200
    patched_apple = next(
        word for word in patched.json()["words"] if word["word"].upper() == "APPLE"
    )
    assert patched.json()["name"] == "colores bis"
    assert patched_apple["definition_en"] == "A sweet red fruit."
    assert patched_apple["synonym_hint"] == "red fruit"
    assert patched_apple["example"] == "I eat an apple every day."

    second_patch = client.patch(
        f"/api/admin/word-lists/{list_id}",
        headers=admin_headers,
        json=patch_payload,
    )
    assert second_patch.status_code == 200
    assert second_patch.json()["name"] == "colores bis"
    assert len(second_patch.json()["words"]) == len(updated_words)

    detail = client.get(
        f"/api/admin/word-lists/{list_id}",
        headers=admin_headers,
    )
    assert detail.status_code == 200
    assert detail.json()["name"] == "colores bis"
