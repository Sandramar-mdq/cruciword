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


def test_non_admin_cannot_use_admin_endpoints(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = test_env
    headers = _register_and_login(client, "noadmin@example.com")
    assert client.get("/api/admin/users", headers=headers).status_code == 403
    assert client.get("/api/admin/metrics", headers=headers).status_code == 403
    assert client.post("/api/admin/teacher-codes", headers=headers).status_code == 403
