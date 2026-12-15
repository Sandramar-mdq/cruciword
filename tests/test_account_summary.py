from __future__ import annotations

import json
import subprocess
from pathlib import Path

SOURCE = Path(__file__).resolve().parents[1] / "static" / "js" / "practiceState.js"

NODE_HARNESS = r"""
const fs = require("fs");
const vm = require("vm");

const source = fs.readFileSync(process.argv[1], "utf8");
const payload = JSON.parse(process.argv[2]);

function makeNode() {
  return { textContent: "", hidden: false };
}

function runCase(item) {
  const nodes = {
    "[data-account-practice]": makeNode(),
    "[data-account-level]": makeNode(),
    "[data-account-progress]": makeNode()
  };
  const listeners = {};
  let user = item.user || null;
  const selection = item.selection || null;
  const record = item.record || {};

  const storage = {
    setScope: function (scope) {
      this.scope = scope;
      return scope;
    },
    getScope: function () {
      return this.scope || "guest";
    },
    getPractice: function () {
      return selection;
    },
    getPuzzleProgress: function () {
      return record;
    }
  };

  const api = {
    currentUser: function () {
      return user;
    },
    getPractice: function () {
      return Promise.resolve(null);
    },
    savePractice: function () {
      return Promise.resolve(null);
    }
  };

  const document = {
    readyState: "complete",
    addEventListener: function (type, handler) {
      listeners[type] = handler;
    },
    dispatchEvent: function () {},
    querySelector: function (selector) {
      return Object.prototype.hasOwnProperty.call(nodes, selector)
        ? nodes[selector]
        : null;
    }
  };

  const window = {
    setTimeout: function () {
      return 0;
    },
    clearTimeout: function () {},
    localStorage: {}
  };
  window.CruciStorage = storage;
  window.CruciApi = api;

  const context = {
    window: window,
    document: document,
    CustomEvent: function (type, init) {
      this.type = type;
      this.detail = init && init.detail;
    },
    Promise: Promise,
    Date: Date,
    Object: Object,
    Array: Array,
    String: String,
    Number: Number,
    Math: Math,
    isFinite: isFinite,
    parseInt: parseInt,
    console: console
  };

  vm.createContext(context);
  vm.runInContext(source, context);

  const visible = !nodes["[data-account-practice]"].hidden;
  const level = nodes["[data-account-level]"].textContent;
  const progress = nodes["[data-account-progress]"].textContent;

  if (item.logout === true) {
    user = null;
    if (listeners["cruciword:authchange"]) {
      listeners["cruciword:authchange"]({ detail: { user: null } });
    }
  }

  return {
    visible: visible,
    level: level,
    progress: progress,
    hiddenAfterLogout: nodes["[data-account-practice]"].hidden
  };
}

console.log(JSON.stringify(payload.cases.map(runCase)));
"""


def _run(cases: list[dict[str, object]]) -> list[dict[str, object]]:
    process = subprocess.run(
        ["node", "-e", NODE_HARNESS, str(SOURCE), json.dumps({"cases": cases})],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert process.returncode == 0, process.stderr
    return json.loads(process.stdout)


def test_account_summary_shows_level_and_progress_for_puzzle_and_pack() -> None:
    results = _run(
        [
            {
                "user": {"id": 7, "username": "ana", "role": "student"},
                "selection": {
                    "source": "puzzles",
                    "level": "A1",
                    "puzzle_id": "4",
                },
                "record": {
                    "bestScore": 2,
                    "totalWords": 5,
                    "completed": False,
                    "detail": {"title": "Primeras palabras", "cefr_level": "A1"},
                },
            },
            {
                "user": {"id": 7, "username": "ana", "role": "student"},
                "selection": {
                    "source": "packs",
                    "level": "A2",
                    "pack_id": "A2-P01",
                    "block_id": "block_01",
                    "mini_id": "mini_01",
                },
                "record": {
                    "bestScore": 1,
                    "totalWords": 6,
                    "completed": False,
                    "detail": {"title": "Daily life", "cefr_level": "A2"},
                },
            },
        ]
    )

    assert results[0]["visible"] is True
    assert results[0]["level"] == "NIVEL CEFR: A1"
    assert "Curso · Primeras palabras · 2 de 5 palabras · En curso" == results[0]["progress"]

    assert results[1]["visible"] is True
    assert results[1]["level"] == "NIVEL CEFR: A2"
    assert "Pack · Daily life · 1 de 6 palabras · En curso" == results[1]["progress"]


def test_account_summary_handles_missing_selection_guest_and_logout() -> None:
    results = _run(
        [
            {
                "user": {"id": 7, "username": "ana", "role": "student"},
                "selection": None,
                "record": {},
            },
            {
                "user": None,
                "selection": None,
                "record": {},
            },
            {
                "user": {"id": 7, "username": "ana", "role": "student"},
                "selection": {"source": "puzzles", "level": "B1", "puzzle_id": "9"},
                "record": {
                    "bestScore": 3,
                    "totalWords": 3,
                    "completed": True,
                    "detail": {"title": "Viaje", "cefr_level": "B1"},
                },
                "logout": True,
            },
        ]
    )

    assert results[0]["visible"] is True
    assert results[0]["level"] == "NIVEL CEFR: —"
    assert "Sin práctica guardada todavía." in results[0]["progress"]

    assert results[1]["visible"] is False

    assert results[2]["visible"] is True
    assert results[2]["progress"].endswith("Completado")
    assert results[2]["hiddenAfterLogout"] is True
