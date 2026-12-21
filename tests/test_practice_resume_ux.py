from __future__ import annotations

import json
import re
import subprocess
from pathlib import Path

from fastapi.testclient import TestClient

BOARD = Path(__file__).resolve().parents[1] / "static" / "js" / "board.js"

SCROLL_HARNESS = r"""
const fs = require("fs");
const vm = require("vm");
const calls = [];
const active = {
  getBoundingClientRect: function () {
    return { left: 150 };
  }
};
const list = {
  scrollWidth: 300,
  clientWidth: 100,
  scrollLeft: 20,
  addEventListener: function () {},
  querySelector: function (selector) {
    return selector === ".cw-clue--active" ? active : null;
  },
  getBoundingClientRect: function () {
    return { left: 50 };
  },
  scrollTo: function (options) {
    calls.push(options);
  }
};
const grid = { querySelectorAll: function () { return []; } };
const board = {
  addEventListener: function () {},
  dispatchEvent: function () {},
  getAttribute: function () { return null; },
  setAttribute: function () {},
  querySelector: function (selector) {
    if (selector === "[data-board-grid]") { return grid; }
    if (selector === "[data-clue-list]") { return list; }
    return null;
  }
};
const document = {
  readyState: "complete",
  visibilityState: "visible",
  activeElement: null,
  addEventListener: function () {},
  getElementById: function () { return null; },
  querySelector: function (selector) {
    return selector === "[data-demo-board]" ? board : null;
  }
};
const window = {
  addEventListener: function () {},
  matchMedia: function () {
    return { matches: process.argv[2] === "reduced" };
  },
  setTimeout: setTimeout,
  clearTimeout: clearTimeout
};
const context = {
  window: window,
  document: document,
  CustomEvent: function (type, init) {
    this.type = type;
    this.detail = init && init.detail;
  },
  Date: Date,
  Promise: Promise,
  console: console,
  parseInt: parseInt,
  isFinite: isFinite,
  Object: Object,
  Array: Array,
  String: String,
  Number: Number,
  JSON: JSON
};
vm.runInNewContext(fs.readFileSync(process.argv[1], "utf8"), context, {
  filename: "board.js"
});
context.window.CruciBoard.scrollActiveClue();
const repeated = context.window.CruciBoard.hintMessage(
  { clue_text: "A red fruit", static_hint: "A red fruit", length: 5 },
  { example: "The apple is red." }
);
const fallback = context.window.CruciBoard.hintMessage(
  { clue_text: "A red fruit", static_hint: "A red fruit", length: 5 },
  { example: "A red fruit" }
);
const synonym = context.window.CruciBoard.hintMessage(
  {
    clue_text: "A red fruit",
    synonym_hint: "red fruit",
    static_hint: "A red fruit",
    length: 5
  },
  { example: "The apple is red." }
);
const alternate = context.window.CruciBoard.hintMessage(
  { clue_text: "A red fruit", static_hint: "red fruit", length: 5 },
  { example: "The apple is red." }
);
console.log(
  JSON.stringify({
    calls: calls,
    repeated: repeated,
    fallback: fallback,
    synonym: synonym,
    alternate: alternate
  })
);
"""


def _client(test_env: tuple[TestClient, object]) -> TestClient:
    client, _ = test_env
    return client


def test_sound_toggle_uses_distinct_accessible_svg_states(
    test_env: tuple[TestClient, object],
) -> None:
    html = _client(test_env).get("/").text

    assert 'class="cw-sound-icon cw-sound-icon--muted"' in html
    assert 'class="cw-sound-icon cw-sound-icon--on"' in html
    assert 'stroke="currentColor"' in html
    assert 'd="M17 8l5 8"' in html
    assert "M17 8c1.5 1.2" in html
    on_icon = re.search(
        r'class="cw-sound-icon cw-sound-icon--on"[\s\S]*?</svg>',
        html,
    )
    muted_icon = re.search(
        r'class="cw-sound-icon cw-sound-icon--muted"[\s\S]*?</svg>',
        html,
    )
    hidden_attr = r"\shidden(?=[\s>])"
    assert on_icon and re.search(hidden_attr, on_icon.group(0))
    assert muted_icon and not re.search(hidden_attr, muted_icon.group(0))


def test_active_clue_uses_high_contrast_accent_in_every_theme(
    test_env: tuple[TestClient, object],
) -> None:
    css = _client(test_env).get("/static/css/themes.css").text

    block = css.split(".cw-clue--active {", 1)[1].split("}", 1)[0]
    assert "background-color: var(--cw-accent);" in block
    assert "color: var(--cw-accent-contrast);" in block
    assert "border-color: var(--cw-outline);" in block
    assert "font-weight: 700;" in block


def test_board_scrolls_active_clue_and_avoids_repeating_definition(
    test_env: tuple[TestClient, object],
) -> None:
    script = _client(test_env).get("/static/js/board.js").text

    assert "function sameText" in script
    assert "sameText(hint, definition)" in script
    assert "resolved.example" in script
    assert "No hay pista para la palabra." in script
    assert "function scrollActiveClue" in script
    assert "clueList.scrollTo({" in script
    assert "prefers-reduced-motion: reduce" in script
    assert "scrollActiveClue();" in script


def test_clue_scroll_aligns_active_item_and_respects_reduced_motion() -> None:
    smooth = subprocess.run(
        ["node", "-e", SCROLL_HARNESS, str(BOARD), "smooth"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    reduced = subprocess.run(
        ["node", "-e", SCROLL_HARNESS, str(BOARD), "reduced"],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )

    assert smooth.returncode == 0, smooth.stderr
    assert reduced.returncode == 0, reduced.stderr
    smooth_result = json.loads(smooth.stdout)
    reduced_result = json.loads(reduced.stdout)
    assert smooth_result["calls"] == [{"left": 120, "behavior": "smooth"}]
    assert reduced_result["calls"] == [{"left": 120, "behavior": "auto"}]
    assert smooth_result["repeated"] == "Ejemplo: The apple is red"
    assert smooth_result["fallback"] == "No hay pista para la palabra."
    assert smooth_result["synonym"] == "Sinónimo: red fruit"
    assert smooth_result["alternate"] == "Pista: red fruit"


def test_portada_keeps_account_first_and_single_entry_action(
    test_env: tuple[TestClient, object],
) -> None:
    html = _client(test_env).get("/").text

    details = re.search(r'<details[^>]*data-extra="cuenta"[^>]*>', html)
    assert details
    assert " open" not in details.group(0)
    picker = re.search(r'<details[^>]*cw-practice-picker[^>]*>', html)
    assert picker
    assert " open" not in picker.group(0)
    assert "Puedes jugar sin cuenta. Pero si quieres llevar tus partidas a otro dispositivo, entra o crea una cuenta cuando quieras." in html
    assert html.index('data-extra="cuenta"') < html.index('id="cw-source-select"')
    assert 'for="cw-source-select">Curso / Packs / Listas</label>' in html
    assert html.index('id="cw-source-select"') < html.index("JUGAR AHORA")
    assert html.count("JUGAR AHORA") == 1
    assert html.index('data-view-panel="tablero"') < html.index('id="pista-ejemplo"')
    assert "Así se ve una pista" in html
    assert "Pista 1" in html
    assert "HAPPY" in html
    assert "The children were happy at the party." in html


def test_tablero_groups_hints_with_check_and_keeps_context_near_board(
    test_env: tuple[TestClient, object],
) -> None:
    html = _client(test_env).get("/").text

    assert html.index("data-check-bar") < html.index("data-check-status")
    assert html.index("data-check-status") < html.index("data-clue-hint")
    assert html.index("data-clue-hint") < html.index("data-clue-audio")
    assert html.index("data-clue-audio") < html.index("data-context-toggle")
    assert html.index("data-context-toggle") < html.index("data-board-grid")
    assert html.index("ESCUCHAR PISTA") < html.index("data-audio-help")
    assert html.index("data-board-grid") < html.index("data-context-panel")
    assert html.index("data-context-panel") < html.index("cw-keyboard")
    assert re.search(r"data-context-panel[^>]*\bhidden\b", html)
    assert html.index("data-board-grid") < html.index("data-help-toggle")
    assert html.index("data-help-toggle") < html.index("data-help-panel")
    assert html.index("data-help-panel") < html.index('id="pista-ejemplo"')
    assert re.search(r"data-help-panel[^>]*\bhidden\b", html)


def test_global_list_resume_guards_against_stale_multiword_puzzle(
    test_env: tuple[TestClient, object],
) -> None:
    client = _client(test_env)
    practice = client.get("/static/js/practiceState.js").text
    board = client.get("/static/js/board.js").text

    assert "GLOBAL_LIST_MAX_WORDS = 5" in practice
    assert "isStaleGlobalDetail" in practice
    assert "globalListIdFromDetail" in practice
    assert "isStaleGlobalDetail" in board
    assert "recoverStaleGlobalDetail" in board
    assert "generateGlobalListPuzzle" in board


def test_practice_state_and_new_api_contract_are_offline_first(
    test_env: tuple[TestClient, object],
) -> None:
    client = _client(test_env)
    html = client.get("/").text
    api = client.get("/static/js/api.js").text
    practice = client.get("/static/js/practiceState.js").text
    storage = client.get("/static/js/storage.js").text
    worker = client.get("/static/sw.js").text

    assert html.index('src="/static/js/api.js"') < html.index(
        'src="/static/js/practiceState.js"'
    )
    assert html.index('src="/static/js/practiceState.js"') < html.index(
        'src="/static/js/board.js"'
    )
    assert '"/api/users/me/practice"' in api
    assert "getPractice: getPractice" in api
    assert "savePractice: savePractice" in api
    assert "flushPending: flushPending" in api
    assert "window.CruciPractice" in practice
    assert "practicerestored" in practice
    assert "renderAccountPractice" in practice
    assert "cruciword:practicechange" in practice
    assert "NIVEL CEFR" in practice
    assert "data-account-practice" in html
    assert "cruciword:practice" in storage
    assert "cruciword:profile" in storage
    assert "migrateLegacyPractice" in storage
    assert "cruciword:practice:user:" in storage or "scopeSuffix" in storage
    assert "practiceState.js" in worker
    assert "cruciword-static-v58" in worker
