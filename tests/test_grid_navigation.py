from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

import pytest
from fastapi.testclient import TestClient

ENGINE = Path(__file__).resolve().parents[1] / "static" / "js" / "grid-engine.js"
NAVIGATION = Path(__file__).resolve().parents[1] / "static" / "js" / "navigation.js"

NAVIGATION_HARNESS = r"""
const fs = require("fs");
const vm = require("vm");
const engine = require(process.argv[1]);
const cells = [];

function classList() {
  const values = new Set();
  return {
    add: function () {
      Array.prototype.forEach.call(arguments, function (name) {
        values.add(name);
      });
    },
    remove: function () {
      Array.prototype.forEach.call(arguments, function (name) {
        values.delete(name);
      });
    },
    contains: function (name) {
      return values.has(name);
    }
  };
}

function cell(row, col, index, clueNumber) {
  const attrs = {
    "data-row": String(row),
    "data-col": String(col),
    "data-cell-index": String(index),
    "data-clue-keys": "1_across",
    "data-clue-number": clueNumber ? "1" : ""
  };
  const letter = { textContent: "" };
  return {
    attrs: attrs,
    letter: letter,
    classList: classList(),
    getAttribute: function (name) {
      return Object.prototype.hasOwnProperty.call(attrs, name)
        ? attrs[name]
        : null;
    },
    setAttribute: function (name, value) {
      attrs[name] = String(value);
    },
    removeAttribute: function (name) {
      delete attrs[name];
    },
    querySelector: function (selector) {
      return selector === ".cw-cell__letter" ? letter : null;
    },
    focus: function () {
      context.document.activeElement = this;
    }
  };
}

for (let index = 0; index < 5; index += 1) {
  cells.push(cell(0, index, index, index === 0));
}

const grid = {
  addEventListener: function () {},
  contains: function (item) {
    return cells.indexOf(item) >= 0;
  },
  querySelectorAll: function (selector) {
    return selector === "[data-cell-index]" || selector === "[data-row][data-col]"
      ? cells
      : [];
  }
};
const board = {
  addEventListener: function () {},
  dispatchEvent: function () {},
  querySelector: function (selector) {
    return selector === "[data-board-grid]" ? grid : null;
  }
};
const status = { textContent: "" };
const context = {
  window: { CruciGridEngine: engine },
  document: {
    readyState: "loading",
    activeElement: null,
    addEventListener: function () {},
    getElementById: function (id) {
      return id === "cw-keyboard-status" ? status : null;
    },
    querySelector: function (selector) {
      return selector === "[data-demo-board]" ? board : null;
    }
  },
  CustomEvent: function (type, init) {
    this.type = type;
    this.detail = init && init.detail;
  }
};

vm.runInNewContext(fs.readFileSync(process.argv[2], "utf8"), context, {
  filename: "navigation.js"
});
context.window.CruciNavigation.refresh();
const initial = context.window.CruciNavigation.getState();
const clicked = context.window.CruciNavigation.selectCell(cells[1]);
const clickFocusElement = context.document.activeElement;
const clickFocus = {
  row: clickFocusElement ? clickFocusElement.getAttribute("data-row") : null,
  col: clickFocusElement ? clickFocusElement.getAttribute("data-col") : null
};
const clickActiveClass = cells[1].classList.contains("cw-cell--active");
context.window.CruciNavigation.selectCellIndex(0);
context.window.CruciNavigation.write("A");
const afterFirst = context.window.CruciNavigation.getState();
const active = context.document.activeElement;
const focus = {
  row: active ? active.getAttribute("data-row") : null,
  col: active ? active.getAttribute("data-col") : null
};
const activeClass = cells[1].classList.contains("cw-cell--active");
context.window.CruciNavigation.write("P");
const afterSecond = context.window.CruciNavigation.getState();

console.log(JSON.stringify({
  initial: initial,
  clicked: clicked,
  clickFocus: clickFocus,
  clickActiveClass: clickActiveClass,
  afterFirst: afterFirst,
  afterSecond: afterSecond,
  focus: focus,
  activeClass: activeClass,
  firstLetter: cells[0].letter.textContent,
  answers: context.window.CruciNavigation.getAnswers()
}));
"""

NODE_HARNESS = r"""
const engine = require(process.argv[1]);
const payload = JSON.parse(process.argv[2]);
const model = engine.buildGridModel(payload.puzzle);
const navigator = engine.createNavigator(model, { letters: payload.letters || {} });

const states = payload.operations.map(function (operation) {
  if (operation.type === "selectCell") {
    return navigator.selectCell(operation.row, operation.col, {
      toggle: operation.toggle === true
    });
  }
  if (operation.type === "selectCellIndex") {
    return navigator.selectCellIndex(operation.index);
  }
  if (operation.type === "selectClue") {
    return navigator.selectClue(operation.key);
  }
  if (operation.type === "toggle") {
    return navigator.toggleDirection();
  }
  if (operation.type === "write") {
    return navigator.writeLetter(operation.letter).state;
  }
  if (operation.type === "erase") {
    return navigator.eraseLetter().state;
  }
  if (operation.type === "move") {
    return navigator.move(operation.key);
  }
  if (operation.type === "answers") {
    return navigator.getAnswers();
  }
  throw new Error("Operación desconocida: " + operation.type);
});

console.log(JSON.stringify({
  states: states,
  final: navigator.getState(),
  answers: navigator.getAnswers(),
  letters: navigator.getLetters()
}));
"""


def run_navigation(
    puzzle: dict[str, Any],
    operations: list[dict[str, Any]],
    letters: dict[str, str] | None = None,
) -> dict[str, Any]:
    payload = {"puzzle": puzzle, "operations": operations, "letters": letters or {}}
    process = subprocess.run(
        ["node", "-e", NODE_HARNESS, str(ENGINE), json.dumps(payload)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert process.returncode == 0, process.stderr
    return json.loads(process.stdout)


def run_navigation_dom() -> dict[str, Any]:
    process = subprocess.run(
        ["node", "-e", NAVIGATION_HARNESS, str(ENGINE), str(NAVIGATION)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert process.returncode == 0, process.stderr
    return json.loads(process.stdout)


def crossing_puzzle() -> dict[str, Any]:
    return {
        "grid_size": {"rows": 5, "cols": 5},
        "words": [
            {
                "id": 1,
                "key": "1_across",
                "word": "APPLE",
                "clue": "Fruta",
                "clueNumber": 1,
                "row": 0,
                "col": 0,
                "direction": "horizontal",
                "length": 5,
            },
            {
                "id": 2,
                "key": "2_down",
                "word": "CAT",
                "clue": "Animal",
                "clueNumber": 2,
                "row": 0,
                "col": 0,
                "direction": "vertical",
                "length": 3,
            },
        ],
    }


def direction_priority_puzzle() -> dict[str, Any]:
    return {
        "grid_size": {"rows": 6, "cols": 6},
        "words": [
            {
                "id": 1,
                "key": "1_across",
                "word": "HI",
                "clue": "Saludo",
                "clueNumber": 1,
                "row": 0,
                "col": 0,
                "direction": "horizontal",
                "length": 2,
            },
            {
                "id": 2,
                "key": "2_down",
                "word": "CAT",
                "clue": "Animal",
                "clueNumber": 2,
                "row": 0,
                "col": 0,
                "direction": "vertical",
                "length": 3,
            },
            {
                "id": 3,
                "key": "3_down",
                "word": "DOG",
                "clue": "Perro",
                "clueNumber": 3,
                "row": 3,
                "col": 3,
                "direction": "vertical",
                "length": 3,
            },
        ],
    }


def gapped_puzzle() -> dict[str, Any]:
    return {
        "grid_size": {"rows": 3, "cols": 6},
        "words": [
            {
                "id": 1,
                "key": "1_across",
                "word": "HI",
                "clue": "Saludo",
                "clueNumber": 1,
                "row": 0,
                "col": 0,
                "direction": "horizontal",
                "length": 2,
            },
            {
                "id": 2,
                "key": "2_down",
                "word": "CAT",
                "clue": "Animal",
                "clueNumber": 2,
                "row": 0,
                "col": 0,
                "direction": "vertical",
                "length": 3,
            },
            {
                "id": 3,
                "key": "3_across",
                "word": "GO",
                "clue": "Salir",
                "clueNumber": 3,
                "row": 0,
                "col": 4,
                "direction": "horizontal",
                "length": 2,
            },
        ],
    }


def a1_crossing_puzzle() -> dict[str, Any]:
    return {
        "grid_size": {"rows": 5, "cols": 5},
        "words": [
            {
                "id": 1,
                "key": "1_down",
                "word": "CUP",
                "clue": "Taza",
                "clueNumber": 1,
                "row": 0,
                "col": 2,
                "direction": "vertical",
                "length": 3,
            },
            {
                "id": 2,
                "key": "2_down",
                "word": "BREAD",
                "clue": "Pan",
                "clueNumber": 2,
                "row": 0,
                "col": 4,
                "direction": "vertical",
                "length": 5,
            },
            {
                "id": 3,
                "key": "3_down",
                "word": "CAT",
                "clue": "Animal",
                "clueNumber": 3,
                "row": 1,
                "col": 0,
                "direction": "vertical",
                "length": 3,
            },
            {
                "id": 4,
                "key": "4_across",
                "word": "APPLE",
                "clue": "Fruta",
                "clueNumber": 4,
                "row": 2,
                "col": 0,
                "direction": "horizontal",
                "length": 5,
            },
            {
                "id": 5,
                "key": "5_across",
                "word": "HAND",
                "clue": "Mano",
                "clueNumber": 5,
                "row": 4,
                "col": 1,
                "direction": "horizontal",
                "length": 4,
            },
        ],
    }


def position(state: dict[str, Any]) -> tuple[int, int]:
    return state["row"], state["col"]


def test_clicking_cell_selects_word_and_toggles_crossing_direction() -> None:
    result = run_navigation(
        crossing_puzzle(),
        [
            {"type": "selectCell", "row": 0, "col": 0, "toggle": True},
            {"type": "selectCell", "row": 0, "col": 0, "toggle": True},
            {"type": "selectCell", "row": 0, "col": 0, "toggle": True},
        ],
    )

    assert [state["direction"] for state in result["states"]] == [
        "horizontal",
        "vertical",
        "horizontal",
    ]
    assert [state["key"] for state in result["states"]] == [
        "1_across",
        "2_down",
        "1_across",
    ]
    assert all(position(state) == (0, 0) for state in result["states"])


def test_clicking_crossing_from_other_cell_prioritizes_active_direction() -> None:
    result = run_navigation(
        direction_priority_puzzle(),
        [
            {"type": "selectClue", "key": "3_down"},
            {"type": "selectCell", "row": 0, "col": 0, "toggle": True},
        ],
    )

    assert result["states"][0]["key"] == "3_down"
    assert result["states"][1]["key"] == "2_down"
    assert result["states"][1]["direction"] == "vertical"
    assert position(result["states"][1]) == (0, 0)
    assert result["states"][1]["index"] == 0


def test_toggle_direction_switches_words_at_crossing() -> None:
    result = run_navigation(
        crossing_puzzle(),
        [
            {"type": "selectCell", "row": 0, "col": 0},
            {"type": "toggle"},
        ],
    )

    assert result["states"][0]["direction"] == "horizontal"
    assert result["states"][1]["direction"] == "vertical"
    assert result["states"][1]["key"] == "2_down"
    assert position(result["states"][1]) == (0, 0)


def test_toggle_direction_is_safe_outside_crossings() -> None:
    result = run_navigation(
        crossing_puzzle(),
        [
            {"type": "selectCell", "row": 0, "col": 2},
            {"type": "toggle"},
        ],
    )

    assert result["states"][1]["key"] == "1_across"
    assert result["states"][1]["direction"] == "horizontal"
    assert position(result["states"][1]) == (0, 2)


def test_typing_advances_to_next_cell_of_active_word_without_skipping() -> None:
    result = run_navigation(
        crossing_puzzle(),
        [
            {"type": "selectCell", "row": 0, "col": 0},
            {"type": "write", "letter": "a"},
        ],
        letters={"0:1": "X"},
    )

    assert result["letters"]["0:0"] == "A"
    assert position(result["states"][1]) == (0, 1)
    assert result["states"][1]["index"] == 1


def test_typing_full_word_advances_exactly_one_cell_per_letter() -> None:
    result = run_navigation(
        crossing_puzzle(),
        [
            {"type": "selectClue", "key": "1_across"},
            {"type": "write", "letter": "A"},
            {"type": "write", "letter": "P"},
            {"type": "write", "letter": "P"},
            {"type": "write", "letter": "L"},
            {"type": "write", "letter": "E"},
        ],
    )

    states = result["states"][1:]
    assert [position(state) for state in states] == [
        (0, 1),
        (0, 2),
        (0, 3),
        (0, 4),
        (0, 4),
    ]
    assert [state["index"] for state in states] == [1, 2, 3, 4, 4]
    assert result["answers"]["1_across"] == "APPLE"


def test_selecting_row_zero_column_zero_and_writing_keeps_sequential_order() -> None:
    result = run_navigation(
        crossing_puzzle(),
        [
            {"type": "selectCell", "row": 0, "col": 0},
            {"type": "write", "letter": "A"},
            {"type": "write", "letter": "P"},
        ],
    )

    assert position(result["states"][0]) == (0, 0)
    assert result["states"][0]["index"] == 0
    assert result["states"][0]["key"] == "1_across"
    assert position(result["states"][1]) == (0, 1)
    assert position(result["states"][2]) == (0, 2)
    assert result["answers"]["1_across"] == "AP"


def test_select_cell_index_zero_selects_first_playable_cell() -> None:
    result = run_navigation(
        crossing_puzzle(),
        [
            {"type": "selectCellIndex", "index": 0},
            {"type": "write", "letter": "A"},
        ],
    )

    assert position(result["states"][0]) == (0, 0)
    assert result["states"][0]["index"] == 0
    assert position(result["states"][1]) == (0, 1)
    assert result["answers"]["1_across"] == "A"


def test_navigation_dom_preserves_row_zero_column_zero_and_focus() -> None:
    result = run_navigation_dom()

    assert result["initial"]["key"] == "1_across"
    assert (result["initial"]["row"], result["initial"]["col"]) == (0, 0)
    assert result["initial"]["index"] == 0
    assert result["clicked"]["key"] == "1_across"
    assert (result["clicked"]["row"], result["clicked"]["col"]) == (0, 1)
    assert result["clicked"]["index"] == 1
    assert result["clickFocus"] == {"row": "0", "col": "1"}
    assert result["clickActiveClass"] is True
    assert (result["afterFirst"]["row"], result["afterFirst"]["col"]) == (0, 1)
    assert (result["afterSecond"]["row"], result["afterSecond"]["col"]) == (0, 2)
    assert result["focus"] == {"row": "0", "col": "1"}
    assert result["activeClass"] is True
    assert result["firstLetter"] == "A"
    assert result["answers"]["1_across"] == "AP"


def test_a1_apple_then_cat_lands_on_filled_crossing_and_continues() -> None:
    result = run_navigation(
        a1_crossing_puzzle(),
        [
            {"type": "selectClue", "key": "4_across"},
            {"type": "write", "letter": "A"},
            {"type": "write", "letter": "P"},
            {"type": "write", "letter": "P"},
            {"type": "write", "letter": "L"},
            {"type": "write", "letter": "E"},
            {"type": "selectClue", "key": "3_down"},
            {"type": "write", "letter": "C"},
            {"type": "write", "letter": "A"},
            {"type": "write", "letter": "T"},
        ],
    )

    states = result["states"]
    assert position(states[7]) == (2, 0)
    assert states[7]["key"] == "3_down"
    assert states[7]["direction"] == "vertical"
    assert position(states[8]) == (3, 0)
    assert position(states[9]) == (3, 0)
    assert result["letters"]["2:0"] == "A"
    assert result["letters"]["1:0"] == "C"
    assert result["letters"]["3:0"] == "T"
    assert result["answers"]["3_down"] == "CAT"
    assert result["answers"]["4_across"] == "APPLE"


def test_a1_cat_then_apple_keeps_crossing_letter_and_answers() -> None:
    result = run_navigation(
        a1_crossing_puzzle(),
        [
            {"type": "selectClue", "key": "3_down"},
            {"type": "write", "letter": "C"},
            {"type": "write", "letter": "A"},
            {"type": "write", "letter": "T"},
            {"type": "selectClue", "key": "4_across"},
            {"type": "write", "letter": "A"},
            {"type": "write", "letter": "P"},
            {"type": "write", "letter": "P"},
            {"type": "write", "letter": "L"},
            {"type": "write", "letter": "E"},
        ],
    )

    states = result["states"]
    assert position(states[1]) == (2, 0)
    assert position(states[2]) == (3, 0)
    assert position(states[3]) == (3, 0)
    assert position(states[5]) == (2, 1)
    assert result["letters"]["2:0"] == "A"
    assert result["answers"]["3_down"] == "CAT"
    assert result["answers"]["4_across"] == "APPLE"


def test_a1_writing_all_words_propagates_shared_letters_without_freezing() -> None:
    result = run_navigation(
        a1_crossing_puzzle(),
        [
            {"type": "selectClue", "key": "1_down"},
            {"type": "write", "letter": "C"},
            {"type": "write", "letter": "U"},
            {"type": "write", "letter": "P"},
            {"type": "selectClue", "key": "5_across"},
            {"type": "write", "letter": "H"},
            {"type": "write", "letter": "A"},
            {"type": "write", "letter": "N"},
            {"type": "write", "letter": "D"},
            {"type": "selectClue", "key": "2_down"},
            {"type": "write", "letter": "B"},
            {"type": "write", "letter": "R"},
            {"type": "write", "letter": "E"},
            {"type": "write", "letter": "A"},
            {"type": "write", "letter": "D"},
            {"type": "selectClue", "key": "3_down"},
            {"type": "write", "letter": "C"},
            {"type": "write", "letter": "A"},
            {"type": "write", "letter": "T"},
            {"type": "selectClue", "key": "4_across"},
            {"type": "write", "letter": "A"},
            {"type": "write", "letter": "P"},
            {"type": "write", "letter": "P"},
            {"type": "write", "letter": "L"},
            {"type": "write", "letter": "E"},
        ],
    )

    assert result["answers"] == {
        "1_down": "CUP",
        "2_down": "BREAD",
        "3_down": "CAT",
        "4_across": "APPLE",
        "5_across": "HAND",
    }
    assert result["letters"]["2:0"] == "A"
    assert result["letters"]["2:2"] == "P"
    assert result["letters"]["2:4"] == "E"
    assert result["letters"]["4:4"] == "D"
    assert position(result["states"][-1]) == (2, 4)


def test_cup_writes_all_three_letters_without_early_stop() -> None:
    result = run_navigation(
        a1_crossing_puzzle(),
        [
            {"type": "selectClue", "key": "1_down"},
            {"type": "write", "letter": "C"},
            {"type": "write", "letter": "U"},
            {"type": "write", "letter": "P"},
        ],
    )

    states = result["states"][1:]
    assert [position(state) for state in states] == [(1, 2), (2, 2), (2, 2)]
    assert [state["index"] for state in states] == [1, 2, 2]
    assert result["answers"]["1_down"] == "CUP"


def test_clicking_middle_cell_of_vertical_word_selects_it_and_allows_completion() -> None:
    result = run_navigation(
        a1_crossing_puzzle(),
        [
            {"type": "selectCell", "row": 1, "col": 2, "toggle": True},
            {"type": "write", "letter": "U"},
            {"type": "write", "letter": "P"},
            {"type": "selectCell", "row": 0, "col": 2, "toggle": True},
            {"type": "write", "letter": "C"},
        ],
    )

    states = result["states"]
    assert states[0]["key"] == "1_down"
    assert states[0]["direction"] == "vertical"
    assert position(states[0]) == (1, 2)
    assert position(states[1]) == (2, 2)
    assert position(states[2]) == (2, 2)
    assert position(states[3]) == (0, 2)
    assert position(states[4]) == (1, 2)
    assert result["answers"]["1_down"] == "CUP"


def test_clicking_middle_cell_of_other_word_switches_to_its_vector() -> None:
    result = run_navigation(
        a1_crossing_puzzle(),
        [
            {"type": "selectClue", "key": "3_down"},
            {"type": "selectCell", "row": 2, "col": 3, "toggle": True},
            {"type": "write", "letter": "L"},
        ],
    )

    states = result["states"]
    assert states[1]["key"] == "4_across"
    assert states[1]["direction"] == "horizontal"
    assert position(states[1]) == (2, 3)
    assert states[1]["index"] == 3
    assert position(states[2]) == (2, 4)
    assert result["answers"]["4_across"] == "L"


def test_clicking_crossing_inside_active_vertical_word_preserves_direction() -> None:
    result = run_navigation(
        a1_crossing_puzzle(),
        [
            {"type": "selectClue", "key": "3_down"},
            {"type": "selectCell", "row": 2, "col": 0, "toggle": True},
            {"type": "selectCell", "row": 2, "col": 0, "toggle": True},
        ],
    )

    assert result["states"][1]["key"] == "3_down"
    assert result["states"][1]["direction"] == "vertical"
    assert result["states"][1]["index"] == 1
    assert position(result["states"][1]) == (2, 0)
    assert result["states"][2]["key"] == "4_across"
    assert result["states"][2]["direction"] == "horizontal"
    assert result["states"][2]["index"] == 0


def test_typing_last_letter_keeps_cursor_on_same_cell() -> None:
    result = run_navigation(
        crossing_puzzle(),
        [
            {"type": "selectCell", "row": 0, "col": 4},
            {"type": "write", "letter": "E"},
        ],
    )

    assert position(result["states"][1]) == (0, 4)
    assert result["states"][1]["index"] == 4
    assert result["letters"]["0:4"] == "E"


def test_backspace_clears_current_cell_and_then_previous_cell() -> None:
    current = run_navigation(
        crossing_puzzle(),
        [
            {"type": "selectCell", "row": 0, "col": 1},
            {"type": "erase"},
        ],
        letters={"0:1": "P"},
    )

    assert position(current["states"][1]) == (0, 1)
    assert "0:1" not in current["letters"]

    previous = run_navigation(
        crossing_puzzle(),
        [
            {"type": "selectCell", "row": 0, "col": 2},
            {"type": "erase"},
        ],
        letters={"0:1": "P"},
    )

    assert position(previous["states"][1]) == (0, 1)
    assert "0:1" not in previous["letters"]


def test_arrows_skip_blocked_cells_and_adjust_active_direction() -> None:
    result = run_navigation(
        gapped_puzzle(),
        [
            {"type": "selectCell", "row": 0, "col": 1},
            {"type": "move", "key": "ArrowRight"},
            {"type": "selectClue", "key": "2_down"},
            {"type": "move", "key": "ArrowDown"},
        ],
    )

    assert position(result["states"][1]) == (0, 4)
    assert result["states"][1]["direction"] == "horizontal"
    assert result["states"][1]["key"] == "3_across"
    assert position(result["states"][3]) == (1, 0)
    assert result["states"][3]["direction"] == "vertical"
    assert result["states"][3]["key"] == "2_down"


def test_clue_click_positions_cursor_at_first_cell() -> None:
    result = run_navigation(
        crossing_puzzle(),
        [
            {"type": "selectCell", "row": 0, "col": 3},
            {"type": "selectClue", "key": "2_down"},
        ],
    )

    assert position(result["states"][1]) == (0, 0)
    assert result["states"][1]["index"] == 0
    assert result["states"][1]["direction"] == "vertical"
    assert result["states"][1]["key"] == "2_down"


def test_answers_are_grouped_by_clue_key() -> None:
    result = run_navigation(
        crossing_puzzle(),
        [
            {"type": "selectClue", "key": "1_across"},
            {"type": "write", "letter": "A"},
            {"type": "write", "letter": "P"},
            {"type": "write", "letter": "P"},
            {"type": "write", "letter": "L"},
            {"type": "write", "letter": "E"},
        ],
    )

    assert result["answers"]["1_across"] == "APPLE"
    assert result["answers"]["2_down"] == "A"


@pytest.mark.parametrize(
    ("key", "expected"),
    [
        ("ArrowLeft", (0, 0)),
        ("ArrowUp", (0, 0)),
    ],
)
def test_arrows_do_not_leave_the_grid(key: str, expected: tuple[int, int]) -> None:
    result = run_navigation(
        crossing_puzzle(),
        [
            {"type": "selectClue", "key": "1_across"},
            {"type": "move", "key": key},
        ],
    )

    assert position(result["states"][1]) == expected


def test_navigation_assets_are_served_and_registered(
    test_env: tuple[TestClient, object],
) -> None:
    client, _ = test_env
    html = client.get("/").text
    css = client.get("/static/css/themes.css").text
    script = client.get("/static/sw.js").text
    engine = client.get("/static/js/grid-engine.js").text
    navigation = client.get("/static/js/navigation.js").text

    assert "/static/js/grid-engine.js" in html
    assert "/static/js/navigation.js" in html
    assert html.index("grid-engine.js") < html.index("board.js")
    assert html.index("board.js") < html.index("navigation.js")
    assert ".cw-cell--word" in css
    assert "/static/js/grid-engine.js" in script
    assert "/static/js/navigation.js" in script
    assert "cruciword-static-v27" in script
    assert "createNavigator" in engine
    assert "cruciword:gridchange" in navigation
    assert "applyState(result.state, true)" in navigation
    assert "https://" not in engine
    assert "https://" not in navigation
