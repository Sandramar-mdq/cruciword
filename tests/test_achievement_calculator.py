from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

SERVICE = Path(__file__).resolve().parents[1] / "static" / "js" / "achievementCalculator.js"

NODE_HARNESS = r"""
const service = require(process.argv[1]);
const payload = JSON.parse(process.argv[2]);
const network = [];

function blocked(name) {
  return function () {
    network.push(name);
    throw new Error("Acceso a red bloqueado");
  };
}

globalThis.fetch = blocked("fetch");
globalThis.XMLHttpRequest = function () { network.push("XMLHttpRequest"); };
globalThis.WebSocket = function () { network.push("WebSocket"); };

const results = (payload.cases || []).map(function (item) {
  const calculator = item.options ? service.create(item.options) : service;
  if (item.type === "wordScore") {
    return calculator.wordScore(item.hintsUsed);
  }
  return calculator.calculate(item.input);
});

console.log(JSON.stringify({ results: results, network: network }));
"""


def run_calculator(cases: list[dict[str, Any]]) -> dict[str, Any]:
    process = subprocess.run(
        ["node", "-e", NODE_HARNESS, str(SERVICE), json.dumps({"cases": cases})],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert process.returncode == 0, process.stderr
    return json.loads(process.stdout)


def test_all_correct_words_without_hints_earn_full_positive_score() -> None:
    result = run_calculator(
        [
            {
                "input": {
                    "correctWords": ["1_across", "2_down", "3_down"],
                    "totalWords": 3,
                    "answers": {
                        "1_across": "APPLE",
                        "2_down": "HOUSE",
                        "3_down": "SUN",
                    },
                    "hintsByWord": {},
                }
            }
        ]
    )

    summary = result["results"][0]
    assert summary["totalPoints"] == 300
    assert [item["points"] for item in summary["words"]] == [100, 100, 100]
    assert summary["message"] == "¡Qué trabajo tan bonito! Estas palabras ya están contigo."
    assert result["network"] == []


def test_hints_reduce_only_their_word_and_never_cross_the_floor() -> None:
    result = run_calculator(
        [
            {
                "input": {
                    "correctWords": ["1_across", "2_down", "3_down"],
                    "totalWords": 3,
                    "answers": {
                        "1_across": "APPLE",
                        "2_down": "HOUSE",
                        "3_down": "SUN",
                    },
                    "hintsByWord": {"1_across": 4, "2_down": 6, "3_down": 1},
                }
            }
        ]
    )

    summary = result["results"][0]
    assert [item["points"] for item in summary["words"]] == [80, 70, 95]
    assert summary["totalPoints"] == 245
    assert all(item["points"] >= 70 for item in summary["words"])


def test_invalid_hint_values_are_treated_as_zero() -> None:
    result = run_calculator(
        [
            {
                "input": {
                    "correctWords": ["1_across"],
                    "totalWords": 1,
                    "answers": {"1_across": "APPLE"},
                    "hintsByWord": {"1_across": -3},
                }
            }
        ]
    )

    assert result["results"][0]["totalPoints"] == 100
    assert result["results"][0]["words"][0]["hintsUsed"] == 0


def test_messages_are_always_encouraging() -> None:
    result = run_calculator(
        [
            {
                "input": {
                    "correctWords": ["1_across"],
                    "totalWords": 4,
                    "answers": {"1_across": "APPLE"},
                }
            },
            {
                "input": {
                    "correctWords": ["1_across", "2_down"],
                    "totalWords": 4,
                    "answers": {"1_across": "APPLE", "2_down": "HOUSE"},
                }
            },
        ]
    )

    messages = [item["message"] for item in result["results"]]
    assert all(message for message in messages)
    assert not any(word in " ".join(messages).lower() for word in ("fallo", "pierde", "penal"))


def test_custom_config_keeps_the_same_friendly_contract() -> None:
    result = run_calculator(
        [
            {
                "options": {"basePoints": 120, "hintPenalty": 2, "floorPoints": 90},
                "input": {
                    "correctWords": ["1_across", "2_down"],
                    "totalWords": 2,
                    "answers": {"1_across": "APPLE", "2_down": "HOUSE"},
                    "hintsByWord": {"1_across": 2, "2_down": 40},
                },
            }
        ]
    )

    summary = result["results"][0]
    assert [item["points"] for item in summary["words"]] == [116, 90]
    assert summary["totalPoints"] == 206


def test_word_score_boundaries_and_floor() -> None:
    result = run_calculator(
        [
            {"type": "wordScore", "hintsUsed": 0},
            {"type": "wordScore", "hintsUsed": 5},
            {"type": "wordScore", "hintsUsed": 6},
            {"type": "wordScore", "hintsUsed": 7},
            {"type": "wordScore", "hintsUsed": 1000000},
            {"type": "wordScore", "hintsUsed": -1},
        ]
    )

    assert result["results"] == [100, 75, 70, 70, 70, 100]
    assert result["network"] == []


def test_word_score_normalizes_invalid_values_to_zero() -> None:
    result = run_calculator(
        [
            {"type": "wordScore", "hintsUsed": "NaN"},
            {"type": "wordScore", "hintsUsed": "Infinity"},
            {"type": "wordScore", "hintsUsed": "abc"},
            {"type": "wordScore", "hintsUsed": None},
        ]
    )

    assert result["results"] == [100, 100, 100, 100]


def test_total_points_is_sum_and_respects_friendly_floor() -> None:
    result = run_calculator(
        [
            {
                "input": {
                    "correctWords": ["1_across", "2_down", "3_across"],
                    "totalWords": 3,
                    "answers": {
                        "1_across": "APPLE",
                        "2_down": "HOUSE",
                        "3_across": "SUN",
                    },
                    "hintsByWord": {"1_across": 0, "2_down": 6, "3_across": 999999},
                }
            }
        ]
    )

    summary = result["results"][0]
    word_points = [item["points"] for item in summary["words"]]
    assert summary["totalPoints"] == sum(word_points)
    assert summary["totalPoints"] >= len(summary["words"]) * 70
    assert word_points == [100, 70, 70]
