from __future__ import annotations

import json
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

PACK_CASES = [
    {
        "pack_id": "A1-P01",
        "block_file": Path(__file__).resolve().parents[1]
        / "app"
        / "data"
        / "packs"
        / "A1"
        / "pack_01"
        / "block_01_daily_life_and_tech.json",
    },
    {
        "pack_id": "A2-P01",
        "block_file": Path(__file__).resolve().parents[1]
        / "app"
        / "data"
        / "packs"
        / "A2"
        / "pack_01"
        / "block_01_home_and_rooms.json",
    },
    {
        "pack_id": "B1-P01",
        "block_file": Path(__file__).resolve().parents[1]
        / "app"
        / "data"
        / "packs"
        / "B1"
        / "pack_01"
        / "block_01_learning.json",
    },
    {
        "pack_id": "B2-P01",
        "block_file": Path(__file__).resolve().parents[1]
        / "app"
        / "data"
        / "packs"
        / "B2"
        / "pack_01"
        / "block_01_work_goals.json",
    },
    {
        "pack_id": "C1-P01",
        "block_file": Path(__file__).resolve().parents[1]
        / "app"
        / "data"
        / "packs"
        / "C1"
        / "pack_01"
        / "block_01_precise_language.json",
    },
]


@pytest.fixture
def client(test_env: tuple[TestClient, object]) -> TestClient:
    test_client, _ = test_env
    return test_client


def _block_payload(block_file: Path) -> dict[str, object]:
    return json.loads(block_file.read_text(encoding="utf-8"))


def test_list_packs_returns_committed_packs(client: TestClient) -> None:
    response = client.get("/api/packs")

    assert response.status_code == 200
    packs = response.json()
    ids = {item["pack_id"] for item in packs}
    assert "A1-P01" in ids
    assert "A2-P01" in ids
    assert "B1-P01" in ids
    assert "B2-P01" in ids
    assert "C1-P01" in ids
    for pack_id in ("A1-P01", "A2-P01", "B1-P01", "B2-P01", "C1-P01"):
        pack = next(item for item in packs if item["pack_id"] == pack_id)
        assert pack["title"]
        assert len(pack["blocks"]) == 4
        assert [block["mini_count"] for block in pack["blocks"]] == [6, 6, 6, 6]
        assert all("file" not in block for block in pack["blocks"])


@pytest.mark.parametrize("case", PACK_CASES, ids=[c["pack_id"] for c in PACK_CASES])
def test_block_detail_sanitizes_answers_and_solutions(client: TestClient, case: dict[str, object]) -> None:
    pack_id = str(case["pack_id"])
    block = _block_payload(case["block_file"])  # type: ignore[arg-type]
    block_id = block["block_id"]
    response = client.get(f"/api/packs/{pack_id}/blocks/{block_id}")

    assert response.status_code == 200
    detail = response.json()
    assert detail["pack_id"] == pack_id
    assert detail["block_id"] == block_id
    assert len(detail["minis"]) == 6
    assert "solutions" not in response.text
    for mini in detail["minis"]:
        assert mini["mini_id"]
        assert mini["grid_size"]["rows"] > 0
        assert mini["grid_size"]["cols"] > 0
        assert mini["clues"]
        assert len(mini["clues"]) == len(mini["placements"])
        assert mini["entries"]
        assert all("answer" not in entry for entry in mini["entries"])
        for clue in mini["clues"]:
            assert clue["definition"].strip()
            assert clue["clue_text"] == clue["definition"]
            assert clue.get("hint") != clue["definition"]
            assert "answer" not in clue


def test_pack_check_endpoint_scores_without_revealing_solutions(
    client: TestClient,
) -> None:
    case = PACK_CASES[0]
    block = _block_payload(case["block_file"])  # type: ignore[arg-type]
    block_id = block["block_id"]
    mini = block["minis"][0]
    mini_id = mini["mini_id"]
    solutions = mini["solutions"]

    response = client.post(
        f"/api/packs/{case['pack_id']}/blocks/{block_id}/minis/{mini_id}/check",
        json={"answers": solutions},
    )

    assert response.status_code == 200
    result = response.json()
    assert result["completed"] is True
    assert result["score"] == len(solutions)
    assert result["total_words"] == len(solutions)
    assert "solutions" not in response.text
    assert "answer" not in response.text


def test_pack_check_endpoint_reports_incorrect_letters(client: TestClient) -> None:
    case = PACK_CASES[0]
    block = _block_payload(case["block_file"])  # type: ignore[arg-type]
    block_id = block["block_id"]
    mini = block["minis"][0]
    mini_id = mini["mini_id"]
    first_key = next(iter(mini["solutions"]))

    response = client.post(
        f"/api/packs/{case['pack_id']}/blocks/{block_id}/minis/{mini_id}/check",
        json={"answers": {first_key: "XXXX"}},
    )

    assert response.status_code == 200
    result = response.json()
    assert result["completed"] is False
    assert result["score"] == 0
    assert first_key in result["incorrect_words"]
    assert len(result["letters"][first_key]) > 0


@pytest.mark.parametrize(
    "path",
    [
        "/api/packs/NO-EXISTE/blocks/NO-EXISTE",
        "/api/packs/A1-P01/blocks/NO-EXISTE",
        "/api/packs/..%2F..%2Fetc/blocks/NO-EXISTE",
    ],
)
def test_unknown_pack_or_block_returns_404(client: TestClient, path: str) -> None:
    assert client.get(path).status_code == 404


def test_unknown_mini_returns_404(client: TestClient) -> None:
    case = PACK_CASES[0]
    block = _block_payload(case["block_file"])  # type: ignore[arg-type]
    response = client.post(
        f"/api/packs/{case['pack_id']}/blocks/{block['block_id']}/minis/NO-EXISTE/check",
        json={"answers": {}},
    )

    assert response.status_code == 404
