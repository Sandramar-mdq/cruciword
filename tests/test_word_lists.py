from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.orm import Session, sessionmaker

from models import Level, Puzzle, User, Word, WordList, word_list_words

TEACHER_EMAIL = "profe-listas@example.com"
STUDENT_EMAIL = "ana-listas@example.com"
OTHER_EMAIL = "otra-listas@example.com"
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


def _create_classroom(client: TestClient, headers: dict[str, str]) -> dict[str, object]:
    response = client.post(
        "/api/classrooms",
        headers=headers,
        json={"name": "Inglés A1", "description": "Grupo base"},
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
            synonym_hint=f"hint for {word}",
        )
        db.add(item)
        db.commit()
        db.refresh(item)
        return int(item.id)


def test_teacher_creates_word_list_with_existing_words(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    classroom = _create_classroom(client, headers)
    apple_id = _seed_word(session_factory, "APPLE", "manzana")
    book_id = _seed_word(session_factory, "BOOK", "libro")

    response = client.post(
        f"/api/classrooms/{classroom['id']}/word-lists",
        headers=headers,
        json={
            "name": "Frutas y lectura",
            "description": "Lista personalizada",
            "word_ids": [apple_id, book_id],
        },
    )
    body = response.json()

    assert response.status_code == 201
    assert body["classroom_id"] == classroom["id"]
    assert body["teacher_id"] > 0
    assert [item["word"] for item in body["words"]] == ["APPLE", "BOOK"]

    with session_factory() as db:
        teacher = db.scalar(select(User).where(User.email == TEACHER_EMAIL))
        stored = db.scalar(select(WordList).where(WordList.id == body["id"]))
        associations = db.execute(
            select(word_list_words).where(word_list_words.c.word_list_id == body["id"])
        ).all()
        assert teacher is not None
        assert stored is not None
        assert stored.teacher_id == teacher.id
        assert len(associations) == 2


def test_word_ids_are_deduplicated_and_missing_ids_return_404(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    classroom = _create_classroom(client, headers)
    word_id = _seed_word(session_factory, "APPLE", "manzana")

    duplicated = client.post(
        f"/api/classrooms/{classroom['id']}/word-lists",
        headers=headers,
        json={"name": "Sin duplicados", "word_ids": [word_id, word_id]},
    )
    missing = client.post(
        f"/api/classrooms/{classroom['id']}/word-lists",
        headers=headers,
        json={"name": "Con falta", "word_ids": [999999]},
    )

    assert duplicated.status_code == 201
    assert len(duplicated.json()["words"]) == 1
    assert missing.status_code == 404


def test_student_cannot_create_word_list(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    teacher_headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    student_headers = _auth_headers(client, STUDENT_EMAIL)
    classroom = _create_classroom(client, teacher_headers)

    response = client.post(
        f"/api/classrooms/{classroom['id']}/word-lists",
        headers=student_headers,
        json={"name": "Prohibida"},
    )

    assert response.status_code == 403


def test_other_teacher_cannot_create_in_foreign_classroom(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    owner_headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    other_headers = _auth_headers(client, OTHER_EMAIL, "teacher", admin_auth=admin_headers)
    classroom = _create_classroom(client, owner_headers)

    response = client.post(
        f"/api/classrooms/{classroom['id']}/word-lists",
        headers=other_headers,
        json={"name": "Ajena"},
    )

    assert response.status_code == 404


def test_enrolled_student_can_list_and_read_word_lists(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    teacher_headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    student_headers = _auth_headers(client, STUDENT_EMAIL)
    classroom = _create_classroom(client, teacher_headers)
    word_id = _seed_word(session_factory, "APPLE", "manzana")

    created = client.post(
        f"/api/classrooms/{classroom['id']}/word-lists",
        headers=teacher_headers,
        json={"name": "Visible", "word_ids": [word_id]},
    ).json()
    joined = client.post(
        "/api/classrooms/join",
        headers=student_headers,
        json={"join_code": classroom["join_code"]},
    )
    assert joined.status_code == 200

    listed = client.get(
        f"/api/classrooms/{classroom['id']}/word-lists",
        headers=student_headers,
    )
    detail = client.get(
        f"/api/word-lists/{created['id']}",
        headers=student_headers,
    )

    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [created["id"]]
    assert detail.status_code == 200
    assert detail.json()["words"][0]["word"] == "APPLE"


def test_student_outside_classroom_cannot_see_word_lists(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    teacher_headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    student_headers = _auth_headers(client, STUDENT_EMAIL)
    classroom = _create_classroom(client, teacher_headers)
    word_id = _seed_word(session_factory, "APPLE", "manzana")

    created = client.post(
        f"/api/classrooms/{classroom['id']}/word-lists",
        headers=teacher_headers,
        json={"name": "Privada", "word_ids": [word_id]},
    ).json()

    listed = client.get(
        f"/api/classrooms/{classroom['id']}/word-lists",
        headers=student_headers,
    )
    detail = client.get(
        f"/api/word-lists/{created['id']}",
        headers=student_headers,
    )

    assert listed.status_code == 404
    assert detail.status_code == 404


def test_word_list_endpoints_require_auth(
    test_env: tuple[TestClient, sessionmaker[Session]],
) -> None:
    client, _ = test_env

    response = client.get("/api/classrooms/1/word-lists")

    assert response.status_code == 401


def _inline_word(word: str, translation: str) -> dict[str, object]:
    return {
        "word": word,
        "translation": translation,
        "level": "A1",
        "theme": "Food",
        "definition_en": f"Definition of {word}.",
        "synonym_hint": f"hint {word.lower()}",
        "example": f"I use {word.lower()} here.",
    }


def test_teacher_creates_and_edits_word_list_with_inline_words(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    classroom = _create_classroom(client, headers)

    created = client.post(
        f"/api/classrooms/{classroom['id']}/word-lists",
        headers=headers,
        json={"name": "Frutas", "words": [_inline_word("apple", "manzana")]},
    )
    assert created.status_code == 201
    created_word = created.json()["words"][0]
    assert created_word["word"] == "APPLE"
    assert created_word["definition_en"] == "Definition of apple."
    assert created_word["synonym_hint"] == "hint apple"
    assert created_word["example"] == "I use apple here."

    patched = client.patch(
        f"/api/classrooms/{classroom['id']}/word-lists/{created.json()['id']}",
        headers=headers,
        json={
            "name": "Frutas nuevas",
            "description": "Lista editada",
            "words": [_inline_word("lemon", "limón")],
        },
    )
    body = patched.json()

    assert patched.status_code == 200
    assert body["name"] == "Frutas nuevas"
    assert body["description"] == "Lista editada"
    assert [item["word"] for item in body["words"]] == ["LEMON"]
    assert body["words"][0]["synonym_hint"] == "hint lemon"
    assert body["words"][0]["example"] == "I use lemon here."

    with session_factory() as db:
        stored = db.scalar(select(Word).where(Word.word == "LEMON", Word.level == Level.A1))
        word_list = db.scalar(select(WordList).where(WordList.id == body["id"]))
        assert stored is not None
        assert stored.synonym_hint == "hint lemon"
        assert stored.example == "I use lemon here."
        assert word_list is not None
        assert [word.word for word in word_list.words] == ["LEMON"]


def test_other_teacher_cannot_edit_foreign_word_list(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    owner_headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    other_headers = _auth_headers(client, OTHER_EMAIL, "teacher", admin_auth=admin_headers)
    classroom = _create_classroom(client, owner_headers)
    created = client.post(
        f"/api/classrooms/{classroom['id']}/word-lists",
        headers=owner_headers,
        json={"name": "Propia", "words": [_inline_word("apple", "manzana")]},
    ).json()

    response = client.patch(
        f"/api/classrooms/{classroom['id']}/word-lists/{created['id']}",
        headers=other_headers,
        json={"name": "Ajena"},
    )

    assert response.status_code == 404


def test_teacher_generates_puzzles_from_word_list(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    classroom = _create_classroom(client, headers)
    created = client.post(
        f"/api/classrooms/{classroom['id']}/word-lists",
        headers=headers,
        json={
            "name": "Frutas cruzadas",
            "words": [
                _inline_word("apple", "manzana"),
                _inline_word("lemon", "limón"),
            ],
        },
    ).json()

    response = client.post(
        f"/api/classrooms/{classroom['id']}/word-lists/{created['id']}/puzzles",
        headers=headers,
    )
    body = response.json()

    assert response.status_code == 201
    assert body["grid_size"]["rows"] >= 1
    assert body["grid_size"]["cols"] >= 1
    assert len(body["clues"]) == 2
    assert len(body["placements"]) == 2
    assert {clue["direction"] for clue in body["clues"]} <= {"across", "down"}

    with session_factory() as db:
        puzzle = db.get(Puzzle, body["id"])
        assert puzzle is not None
        assert puzzle.classroom_id == classroom["id"]
        assert len(puzzle.puzzle_words) == 2

    repeated = client.post(
        f"/api/classrooms/{classroom['id']}/word-lists/{created['id']}/puzzles",
        headers=headers,
    )
    assert repeated.status_code == 201
    assert repeated.json()["id"] != body["id"]
    assert repeated.json()["title"] != body["title"]


def test_generate_puzzle_requires_usable_words(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    classroom = _create_classroom(client, headers)
    created = client.post(
        f"/api/classrooms/{classroom['id']}/word-lists",
        headers=headers,
        json={"name": "Una sola", "words": [_inline_word("apple", "manzana")]},
    ).json()

    response = client.post(
        f"/api/classrooms/{classroom['id']}/word-lists/{created['id']}/puzzles",
        headers=headers,
    )

    assert response.status_code == 422
    assert "al menos dos" in response.json()["detail"].lower()


def test_generate_puzzle_reports_words_without_crossing(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    classroom = _create_classroom(client, headers)
    created = client.post(
        f"/api/classrooms/{classroom['id']}/word-lists",
        headers=headers,
        json={
            "name": "Sin cruces",
            "words": [
                _inline_word("cat", "gato"),
                _inline_word("dog", "perro"),
            ],
        },
    ).json()

    response = client.post(
        f"/api/classrooms/{classroom['id']}/word-lists/{created['id']}/puzzles",
        headers=headers,
    )

    assert response.status_code == 422
    assert "cruzar" in response.json()["detail"].lower()


def test_student_cannot_generate_puzzle(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    teacher_headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    student_headers = _auth_headers(client, STUDENT_EMAIL)
    classroom = _create_classroom(client, teacher_headers)
    created = client.post(
        f"/api/classrooms/{classroom['id']}/word-lists",
        headers=teacher_headers,
        json={
            "name": "Solo docente",
            "words": [
                _inline_word("apple", "manzana"),
                _inline_word("lemon", "limón"),
            ],
        },
    ).json()

    response = client.post(
        f"/api/classrooms/{classroom['id']}/word-lists/{created['id']}/puzzles",
        headers=student_headers,
    )

    assert response.status_code == 403

def test_generate_puzzle_uses_updated_english_clue_for_existing_word(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, session_factory = test_env
    headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    classroom = _create_classroom(client, headers)
    with session_factory() as db:
        db.add(
            Word(
                word="MARCH",
                translation="marzo",
                level=Level.A1,
                theme="Calendar",
                definition_en="marzo",
                synonym_hint=None,
            )
        )
        db.commit()

    created = client.post(
        f"/api/classrooms/{classroom['id']}/word-lists",
        headers=headers,
        json={
            "name": "Meses",
            "words": [
                {
                    "word": "MARCH",
                    "translation": "marzo",
                    "level": "A1",
                    "theme": "Calendar",
                    "definition_en": "early autumn",
                    "synonym_hint": None,
                    "is_power": False,
                },
                _inline_word("charm", "encanto"),
            ],
        },
    ).json()

    response = client.post(
        f"/api/classrooms/{classroom['id']}/word-lists/{created['id']}/puzzles",
        headers=headers,
    )

    assert response.status_code == 201
    clues = [item["clue_text"] for item in response.json()["clues"]]
    assert "early autumn" in clues
    assert "marzo" not in clues

def test_global_word_list_detail_preserves_example_for_edit(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env

    created = client.post(
        "/api/admin/word-lists",
        headers=admin_headers,
        json={
            "name": "Global con contexto",
            "words": [
                {
                    "word": "MARCH",
                    "translation": "marzo",
                    "level": "A1",
                    "theme": "Calendar",
                    "definition_en": "early autumn",
                    "synonym_hint": "third month",
                    "example": "We march in March.",
                    "is_power": False,
                }
            ],
        },
    )
    assert created.status_code == 201
    list_id = created.json()["id"]

    detail = client.get(f"/api/admin/word-lists/{list_id}", headers=admin_headers)
    assert detail.status_code == 200
    word = detail.json()["words"][0]
    assert word["definition_en"] == "early autumn"
    assert word["synonym_hint"] == "third month"
    assert word["example"] == "We march in March."


def test_inline_word_rejects_missing_definition_en(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    classroom = _create_classroom(client, headers)

    response = client.post(
        f"/api/classrooms/{classroom['id']}/word-lists",
        headers=headers,
        json={
            "name": "Incompleta",
            "words": [
                {
                    "word": "APPLE",
                    "translation": "manzana",
                    "level": "A1",
                    "theme": "Food",
                    "synonym_hint": "fruit",
                    "example": "I eat an apple.",
                }
            ],
        },
    )

    assert response.status_code == 422
    assert "definition_en" in str(response.json())


def test_inline_word_accepts_hint_alias_for_synonym_hint(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    classroom = _create_classroom(client, headers)

    response = client.post(
        f"/api/classrooms/{classroom['id']}/word-lists",
        headers=headers,
        json={
            "name": "Alias",
            "words": [
                {
                    "word": "PEAR",
                    "translation": "pera",
                    "level": "A1",
                    "theme": "Food",
                    "definition_en": "A sweet green fruit.",
                    "hint": "green fruit",
                    "example": "A pear is sweet.",
                }
            ],
        },
    )

    assert response.status_code == 201
    word = response.json()["words"][0]
    assert word["synonym_hint"] == "green fruit"
    assert word["example"] == "A pear is sweet."


def test_generated_puzzle_payload_includes_words_in_context_examples(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    headers = _auth_headers(client, TEACHER_EMAIL, "teacher", admin_auth=admin_headers)
    classroom = _create_classroom(client, headers)

    created = client.post(
        f"/api/classrooms/{classroom['id']}/word-lists",
        headers=headers,
        json={
            "name": "Contexto generado",
            "words": [_inline_word("apple", "manzana"), _inline_word("grape", "uva")],
        },
    )
    assert created.status_code == 201

    response = client.post(
        f"/api/classrooms/{classroom['id']}/word-lists/{created.json()['id']}/puzzles",
        headers=headers,
    )
    body = response.json()

    assert response.status_code == 201
    assert len(body["clues"]) == 2
    assert {clue["example"] for clue in body["clues"]} == {
        "I use apple here.",
        "I use grape here.",
    }


def test_public_global_word_lists_and_puzzle_need_no_session(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    apple = _inline_word("apple", "manzana")
    apple["definition_en"] = "A sweet fruit, round and red."
    apple["example"] = "I eat apple, often."
    created = client.post(
        "/api/admin/word-lists",
        headers=admin_headers,
        json={"name": "Global pública", "words": [apple, _inline_word("grape", "uva")]},
    )
    assert created.status_code == 201
    list_id = created.json()["id"]

    listed = client.get("/api/word-lists/global")

    assert listed.status_code == 200
    assert any(item["name"] == "Global pública" for item in listed.json())

    puzzle = client.post(f"/api/word-lists/global/{list_id}/puzzles")

    assert puzzle.status_code == 201
    body = puzzle.json()
    assert body["classroom_id"] is None
    assert any(clue["example"] == "I eat apple, often." for clue in body["clues"])


def test_global_list_puzzle_never_exceeds_five_words(
    test_env: tuple[TestClient, sessionmaker[Session]],
    admin_headers: dict[str, str],
) -> None:
    client, _ = test_env
    words = [
        _inline_word("apple", "manzana"),
        _inline_word("book", "libro"),
        _inline_word("piano", "piano"),
        _inline_word("water", "agua"),
        _inline_word("cat", "gato"),
        _inline_word("hand", "mano"),
        _inline_word("bread", "pan"),
        _inline_word("cup", "taza"),
    ]
    created = client.post(
        "/api/admin/word-lists",
        headers=admin_headers,
        json={"name": "Global larga", "words": words},
    )
    assert created.status_code == 201

    puzzle = client.post(f"/api/word-lists/global/{created.json()['id']}/puzzles")

    assert puzzle.status_code == 201
    body = puzzle.json()
    assert body["classroom_id"] is None
    assert len(body["clues"]) == 5
