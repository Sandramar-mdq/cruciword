from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

SOURCE = Path(__file__).resolve().parents[1] / "static" / "js" / "board.js"

NODE_HARNESS = r"""
const fs = require("fs");
const vm = require("vm");

const source = fs.readFileSync(process.argv[1], "utf8");
const listeners = {};
const documentListeners = {};
const calls = [];
const ambientCalls = [];
const summaryCalls = [];
const persisted = [];
const completed = process.argv[2] === "completed";
const checkCount = parseInt(process.argv[3] || "1", 10);
const clickClue = process.argv[4] === "clue";
const browserSpeech = { speak: 0, cancel: 0, utterance: 0, getVoices: 0 };
const webAudio = { contexts: 0, gains: 0, oscillators: 0, resumes: 0, connects: 0, starts: 0, stops: 0 };

function classList() {
  const values = new Set();
  return {
    add: function (name) { values.add(name); },
    remove: function () {
      Array.prototype.slice.call(arguments).forEach(function (name) { values.delete(name); });
    },
    toggle: function (name, force) {
      if (force) { values.add(name); } else { values.delete(name); }
      return values.has(name);
    },
    contains: function (name) { return values.has(name); }
  };
}

function makeCell(row, col, index, letter) {
  const letterNode = { textContent: letter };
  return {
    row: row,
    col: col,
    classList: classList(),
    querySelector: function (selector) {
      return selector === ".cw-cell__letter" ? letterNode : null;
    },
    getAttribute: function (name) {
      if (name === "data-row") { return String(row); }
      if (name === "data-col") { return String(col); }
      if (name === "data-cell-index") { return String(index); }
      return null;
    },
    setAttribute: function () {},
    removeAttribute: function () {},
    focus: function () {}
  };
}

const answers = {
  "1_across": "APLE",
  "2_down": "A  PLE",
  "3_down": ""
};

const cells = [
  makeCell(0, 0, 0, "A"),
  makeCell(0, 1, 1, "P"),
  makeCell(0, 2, 2, "L"),
  makeCell(0, 3, 3, "E"),
  makeCell(1, 0, 4, "P"),
  makeCell(2, 0, 5, ""),
  makeCell(3, 0, 6, "P"),
  makeCell(4, 0, 7, "L"),
  makeCell(5, 0, 8, "E"),
  makeCell(6, 0, 9, "")
];

const detail = {
  id: 7,
  grid_size: { rows: 7, cols: 5 },
  clues: [
    { number: 1, direction: "across", length: 4, clue_text: "FRUTA" },
    { number: 2, direction: "down", length: 7, clue_text: "VERTICAL" },
    { number: 3, direction: "down", length: 1, clue_text: "SIN ESCRIBIR" }
  ],
  placements: [
    { clue_key: "1_across", row: 0, col: 0, direction: "across" },
    { clue_key: "2_down", row: 0, col: 0, direction: "down" }
  ]
};

function findButtons(nodes, output) {
  nodes.forEach(function (node) {
    if (node.getAttribute && node.getAttribute("data-focus-clue")) {
      output.push(node);
    }
    if (node.children) {
      findButtons(node.children, output);
    }
  });
  return output;
}

function makeElement(tag) {
  const attributes = {};
  return {
    tagName: tag,
    children: [],
    className: "",
    textContent: "",
    classList: classList(),
    setAttribute: function (name, value) { attributes[name] = value; },
    getAttribute: function (name) {
      return Object.prototype.hasOwnProperty.call(attributes, name) ? attributes[name] : null;
    },
    closest: function (selector) {
      return selector === "[data-focus-clue]" && this.getAttribute("data-focus-clue")
        ? this
        : null;
    },
    appendChild: function (child) { this.children.push(child); return child; }
  };
}

const grid = {
  style: { setProperty: function () {} },
  querySelectorAll: function () { return cells; }
};

const clueList = {
  innerHTML: "",
  items: [],
  appendChild: function (node) { this.items.push(node); return node; },
  querySelectorAll: function () { return findButtons(this.items, []); },
  addEventListener: function (type, handler) { listeners["clueList:" + type] = handler; }
};

const status = { textContent: "", className: "" };
const score = { textContent: "" };
const clue = { setAttribute: function () {} };
const clueNumber = { textContent: "" };
const clueCopy = { textContent: "" };
const select = {
  innerHTML: "",
  value: "",
  appendChild: function () {},
  addEventListener: function () {}
};

const board = {
  getAttribute: function (name) { return name === "data-puzzle-id" ? "7" : null; },
  setAttribute: function () {},
  dispatchEvent: function () {},
  querySelector: function (selector) {
    if (selector === "[data-board-grid]") { return grid; }
    if (selector === "[data-clue-list]") { return clueList; }
    if (selector === "[data-level-select]") { return select; }
    if (selector === "[data-puzzle-select]") { return select; }
    if (selector === "[data-clue-text]") { return clue; }
    if (selector === "[data-clue-number]") { return clueNumber; }
    if (selector === "[data-clue-copy]") { return clueCopy; }
    if (selector === "[data-check-status]") { return status; }
    if (selector === "[data-score-status]") { return score; }
    return null;
  },
  addEventListener: function (type, handler) { listeners["board:" + type] = handler; }
};

const document = {
  readyState: "complete",
  querySelector: function () { return board; },
  createElement: makeElement,
  createTextNode: function (text) { return { textContent: text }; },
  addEventListener: function (type, handler) { documentListeners[type] = handler; }
};

const result = {
  letters: {
    "1_across": [true, true, false, true],
    "2_down": [true, false, true, true, true, true, true]
  },
  correct_words: completed ? ["1_across", "2_down"] : [],
  incorrect_words: completed ? [] : ["1_across", "2_down", "3_down"],
  score: completed ? 2 : 10,
  total_words: 3,
  completed: completed,
  message: completed ? "¡Excelente, crucigrama completo!" : "Revisa estas letras con calma."
};

const api = {
  loadPuzzles: function () { return Promise.resolve([]); },
  request: function (url) {
    if (url === "/api/puzzles/7") { return Promise.resolve({ data: detail }); }
    return Promise.resolve(null);
  },
  checkAnswers: function (puzzleId, submitted) {
    calls.push({ puzzleId: puzzleId, answers: submitted });
    return Promise.resolve(result);
  }
};

function FakeUtterance(text) {
  browserSpeech.utterance += 1;
  this.text = text;
}
function FakeAudioContext() {
  webAudio.contexts += 1;
  this.currentTime = 0;
  this.destination = {};
  this.createGain = function () { webAudio.gains += 1; return { gain: { value: 1, setValueAtTime: function () {}, linearRampToValueAtTime: function () {}, exponentialRampToValueAtTime: function () {}, cancelScheduledValues: function () {} }, connect: function () { webAudio.connects += 1; } }; };
  this.createOscillator = function () { webAudio.oscillators += 1; return { type: "sine", frequency: { value: 440 }, connect: function () { webAudio.connects += 1; }, start: function () { webAudio.starts += 1; }, stop: function () { webAudio.stops += 1; } }; };
  this.resume = function () { webAudio.resumes += 1; return Promise.resolve(); };
}

const context = {
  window: {
    CruciApi: api,
    CruciStorage: {
      getPuzzleProgress: function () { return {}; },
      saveProgress: function () {}
    },
    CruciGridEngine: {
      buildGridModel: function () { return {}; },
      renderGrid: function () {}
    },
    CruciNavigation: {
      getAnswers: function () { return answers; },
      selectClue: function () {}
    },
    CruciKeyboard: { refresh: function () {} },
    CruciAmbientAudio: {
      unlock: function () { ambientCalls.push("unlock"); },
      playCompletion: function () { ambientCalls.push("completion"); },
      playClueClick: function () { ambientCalls.push("clueClick"); }
    },
    CruciAchievementCalculator: {
      calculate: function (input) {
        var data = input || {};
        var answers = data.answers || {};
        var hints = data.hintsByWord || {};
        var words = (data.correctWords || []).map(function (clueKey) {
          return {
            clueKey: clueKey,
            word: String(answers[clueKey] || "").toUpperCase(),
            hintsUsed: Number(hints[clueKey]) || 0,
            points: Math.max(70, 100 - 5 * (Number(hints[clueKey]) || 0))
          };
        });
        return {
          totalPoints: words.reduce(function (sum, item) { return sum + item.points; }, 0),
          correctWords: words.length,
          totalWords: data.totalWords || 0,
          words: words,
          message: "¡Qué trabajo tan bonito!"
        };
      }
    },
    CruciProgressSync: {
      syncCompletion: function (payload) { persisted.push(payload); return Promise.resolve({}); }
    },
    CruciPostGameSummary: {
      open: function (summary) { summaryCalls.push(summary); }
    }
  },
  document: document,
  navigator: { onLine: true },
  CustomEvent: function () {},
  SpeechSynthesisUtterance: FakeUtterance,
  speechSynthesis: {
    getVoices: function () { browserSpeech.getVoices += 1; return []; },
    speak: function () { browserSpeech.speak += 1; },
    cancel: function () { browserSpeech.cancel += 1; }
  },
  AudioContext: FakeAudioContext,
  webkitAudioContext: FakeAudioContext,
  console: console
};

vm.runInNewContext(source, context);

function cellAt(row, col) {
  return cells.find(function (cell) { return cell.row === row && cell.col === col; });
}

function buttonFor(clueKey) {
  return clueList.querySelectorAll().find(function (button) {
    return button.getAttribute("data-focus-clue") === clueKey;
  });
}

function has(target, className) {
  return target.classList.contains(className);
}

function snapshot() {
  return {
    calls: calls.slice(),
    correctCell: has(cellAt(0, 0), "cw-cell--correct"),
    reviewCell: has(cellAt(0, 2), "cw-cell--review"),
    neutralEmptyCell: !has(cellAt(2, 0), "cw-cell--review") && !has(cellAt(2, 0), "cw-cell--correct"),
    reviewClue: has(buttonFor("1_across"), "cw-clue--review"),
    neutralUntouchedClue: !has(buttonFor("3_down"), "cw-clue--review"),
    statusText: status.textContent,
    statusKind: status.className,
    ambientCalls: ambientCalls.slice(),
    summaryCalls: summaryCalls.slice(),
    persisted: persisted.slice(),
    hintCounts: context.window.CruciBoard.getHintCounts(),
    browserSpeech: Object.assign({}, browserSpeech),
    webAudio: Object.assign({}, webAudio)
  };
}

setImmediate(function () {
  (async function () {
    for (let index = 0; index < checkCount; index += 1) {
      await context.window.CruciBoard.checkNow();
    }
    const afterCheck = snapshot();
    let afterClueClick = null;
    if (clickClue && listeners["clueList:click"]) {
      listeners["clueList:click"]({ target: buttonFor("1_across") });
      afterClueClick = snapshot();
    }
    listeners["board:cruciword:boardchange"]();
    console.log(JSON.stringify({
      afterCheck: afterCheck,
      afterClueClick: afterClueClick,
      afterEdit: snapshot()
    }));
  })().catch(function (error) {
    console.error(error);
    process.exitCode = 1;
  });
});
"""


def run_check(
    completed: bool = False,
    checks: int = 1,
    click_clue: bool = False,
) -> dict[str, Any]:
    process = subprocess.run(
        [
            "node",
            "-e",
            NODE_HARNESS,
            str(SOURCE),
            "completed" if completed else "pending",
            str(checks),
            "clue" if click_clue else "none",
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert process.returncode == 0, process.stderr
    return json.loads(process.stdout)


def test_check_request_and_kind_feedback() -> None:
    result = run_check()
    after_check = result["afterCheck"]

    assert after_check["calls"] == [
        {
            "puzzleId": 7,
            "answers": {
                "1_across": "APLE",
                "2_down": "A  PLE",
                "3_down": "",
            },
        }
    ]
    assert after_check["correctCell"] is True
    assert after_check["reviewCell"] is True
    assert after_check["neutralEmptyCell"] is True
    assert after_check["reviewClue"] is True
    assert after_check["neutralUntouchedClue"] is True
    assert after_check["statusText"] == "Revisa estas letras con calma."
    assert after_check["statusKind"] == "cw-feedback cw-feedback--review"
    assert after_check["ambientCalls"] == ["unlock"]


def test_editing_clears_feedback_without_new_requests() -> None:
    result = run_check()
    after_edit = result["afterEdit"]

    assert after_edit["correctCell"] is False
    assert after_edit["reviewCell"] is False
    assert after_edit["reviewClue"] is False
    assert after_edit["statusText"] == "Escribe y pulsa ✓ cuando quieras ver tu avance."
    assert after_edit["statusKind"] == "cw-feedback"
    assert after_edit["ambientCalls"] == ["unlock"]
    assert len(after_edit["calls"]) == 1


def test_completed_puzzle_plays_one_gentle_chord() -> None:
    result = run_check(completed=True, checks=2)
    after_check = result["afterCheck"]

    assert after_check["ambientCalls"] == ["unlock", "completion", "unlock"]
    assert after_check["statusKind"] == "cw-feedback cw-feedback--success"
    assert len(after_check["summaryCalls"]) == 1
    assert after_check["summaryCalls"][0]["totalPoints"] == 200
    assert [item["word"] for item in after_check["summaryCalls"][0]["words"]] == [
        "APLE",
        "A  PLE",
    ]
    assert len(after_check["persisted"]) == 1
    record = after_check["persisted"][0]
    assert record["puzzleId"] == 7
    assert record["achievementScore"] == 200
    assert [item["word"] for item in record["learnedWords"]] == ["APLE", "A  PLE"]
    assert record["hintMetrics"] == {"totalHints": 0, "byWord": {}}
    assert record["backendPayload"]["hints_used"] == 0


def test_explicit_clue_click_plays_soft_click_only() -> None:
    result = run_check(click_clue=True)

    assert result["afterCheck"]["ambientCalls"] == ["unlock"]
    assert result["afterClueClick"] is not None
    assert result["afterClueClick"]["ambientCalls"] == ["unlock", "clueClick"]
    assert result["afterClueClick"]["hintCounts"] == {"1_across": 1}
    assert result["afterClueClick"]["summaryCalls"] == []


def test_board_actions_create_no_real_browser_audio_nodes() -> None:
    result = run_check(completed=True, click_clue=True)

    for snapshot in (result["afterCheck"], result["afterClueClick"], result["afterEdit"]):
        assert snapshot["browserSpeech"]["speak"] == 0
        assert snapshot["browserSpeech"]["cancel"] == 0
        assert snapshot["browserSpeech"]["utterance"] == 0
        assert snapshot["webAudio"]["contexts"] == 0
        assert snapshot["webAudio"]["gains"] == 0
        assert snapshot["webAudio"]["oscillators"] == 0
        assert snapshot["webAudio"]["resumes"] == 0
        assert snapshot["webAudio"]["connects"] == 0
        assert snapshot["webAudio"]["starts"] == 0
        assert snapshot["webAudio"]["stops"] == 0
