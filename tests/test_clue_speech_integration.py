from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
SERVICE = ROOT / "static" / "js" / "localSpeechService.js"
AUDIO = ROOT / "static" / "js" / "audio.js"

NODE_HARNESS = r"""
const service = require(process.argv[1]);
const payload = process.argv[3] ? JSON.parse(process.argv[3]) : {};
const network = [];

function blocked(name) {
  return function () {
    network.push(name);
    throw new Error("Acceso a red bloqueado");
  };
}

globalThis.fetch = blocked("fetch");
globalThis.XMLHttpRequest = function () {
  network.push("XMLHttpRequest");
};
globalThis.WebSocket = function () {
  network.push("WebSocket");
};
globalThis.EventSource = function () {
  network.push("EventSource");
};

const spoken = [];
const events = [];
let cancellations = 0;
let stored = false;
let lastUtterance = null;
const listeners = [];

function FakeCustomEvent(type, options) {
  this.type = type;
  this.detail = options && options.detail ? options.detail : {};
}
globalThis.CustomEvent = FakeCustomEvent;

function FakeUtterance(text) {
  this.text = text;
  this.lang = "";
  this.rate = null;
  this.voice = null;
}

const button = {
  disabled: false,
  textContent: "",
  attributes: {},
  setAttribute: function (name, value) {
    this.attributes[name] = value;
  },
  getAttribute: function (name) {
    return Object.prototype.hasOwnProperty.call(this.attributes, name)
      ? this.attributes[name]
      : null;
  },
  addEventListener: function (type, handler) {
    listeners.push({ type: type, handler: handler });
  }
};

const clue = {
  attributes: {
    "data-clue-audio-text": "A round fruit that grows on a tree. red fruit",
    "data-clue-definition": "A round fruit that grows on a tree.",
    "data-clue-example": "red fruit",
    "data-clue-key": "1_across"
  },
  textContent: "A round fruit that grows on a tree.",
  getAttribute: function (name) {
    return this.attributes[name] || null;
  },
  setAttribute: function (name, value) {
    this.attributes[name] = value;
  }
};

const status = {
  attributes: {},
  hidden: true,
  textContent: "",
  setAttribute: function (name, value) {
    this.attributes[name] = value;
  },
  getAttribute: function (name) {
    return Object.prototype.hasOwnProperty.call(this.attributes, name)
      ? this.attributes[name]
      : null;
  },
  removeAttribute: function (name) {
    delete this.attributes[name];
  }
};

const help = { open: false };

globalThis.document = {
  querySelector: function (selector) {
    if (selector === "[data-clue-audio]") {
      return button;
    }
    if (selector === "[data-clue-text]") {
      return clue;
    }
    if (selector === "[data-audio-status]") {
      return status;
    }
    return null;
  },
  querySelectorAll: function (selector) {
    if (selector === "[data-audio-help]") {
      return [help];
    }
    return [];
  },
  dispatchEvent: function (event) {
    events.push({ type: event.type, detail: event.detail });
  }
};

globalThis.window = {
  SpeechSynthesisUtterance: FakeUtterance,
  speechSynthesis: {
    getVoices: function () {
      return [{ name: "American", lang: "en-US" }];
    },
    speak: function (utterance) {
      if (payload.failSpeech) {
        throw new Error("fallo de voz simulado");
      }
      spoken.push({
        text: utterance.text,
        lang: utterance.lang,
        rate: utterance.rate,
        voice: utterance.voice ? utterance.voice.name : null
      });
      lastUtterance = utterance;
    },
    cancel: function () {
      cancellations += 1;
    }
  },
  CruciStorage: {
    getAudio: function () {
      return stored;
    },
    setAudio: function (value) {
      stored = value === true;
    }
  }
};

globalThis.window.CruciLocalSpeech = service;
require(process.argv[2]);

function snapshot() {
  return {
    disabled: button.disabled,
    label: button.textContent,
    pressed: button.attributes["aria-pressed"] || null,
    spoken: spoken.slice(),
    events: events.slice(),
    cancellations: cancellations,
    stored: stored,
    statusHidden: status.hidden,
    statusText: status.textContent,
    statusWarning: status.attributes["data-audio-warning"] || null,
    helpOpen: help.open,
    clickListeners: listeners.filter(function (item) {
      return item.type === "click";
    }).length,
    network: network.slice()
  };
}

const initial = snapshot();
listeners[0].handler({ type: "click" });
const afterFirstClick = snapshot();
listeners[0].handler({ type: "click" });
const afterSecondClick = snapshot();

console.log(
  JSON.stringify({
    initial: initial,
    afterFirstClick: afterFirstClick,
    afterSecondClick: afterSecondClick,
    hasCompletionCallback: !!(
      lastUtterance && typeof lastUtterance.onend === "function"
    )
  })
);
"""


def run_audio_harness(payload: dict[str, Any] | None = None) -> dict[str, Any]:
    process = subprocess.run(
        [
            "node",
            "-e",
            NODE_HARNESS,
            str(SERVICE),
            str(AUDIO),
            json.dumps(payload or {}),
        ],
        capture_output=True,
        text=True,
        check=False,
    )
    assert process.returncode == 0, process.stderr
    return json.loads(process.stdout)


def test_audio_module_only_speaks_after_explicit_click() -> None:
    result = run_audio_harness()
    initial = result["initial"]
    first = result["afterFirstClick"]
    second = result["afterSecondClick"]

    assert initial["disabled"] is False
    assert initial["spoken"] == []
    assert initial["label"] == "ESCUCHAR PISTA"
    assert initial["pressed"] == "false"
    assert initial["statusHidden"] is True
    assert initial["helpOpen"] is False
    assert initial["clickListeners"] == 1
    assert result["hasCompletionCallback"] is True

    assert len(first["spoken"]) == 1
    assert first["spoken"][0]["text"] == "A round fruit that grows on a tree. red fruit"
    assert first["spoken"][0]["lang"] == "en-US"
    assert first["spoken"][0]["rate"] == 0.85
    assert first["label"] == "DETENER LECTURA"
    assert first["pressed"] == "true"
    assert first["stored"] is True
    assert first["statusHidden"] is True
    assert first["statusWarning"] is None
    assert first["helpOpen"] is False
    assert first["events"] == [
        {"type": "cruciword:hintused", "detail": {"clueKey": "1_across"}}
    ]

    assert len(second["spoken"]) == 1
    assert second["cancellations"] == first["cancellations"] + 1
    assert second["label"] == "ESCUCHAR PISTA"
    assert second["pressed"] == "false"
    assert second["stored"] is False
    assert second["network"] == []


def test_audio_surfaces_warning_and_opens_help_when_speech_fails() -> None:
    result = run_audio_harness({"failSpeech": True})
    first = result["afterFirstClick"]

    assert first["spoken"] == []
    assert first["stored"] is False
    assert first["label"] == "ESCUCHAR PISTA"
    assert first["pressed"] == "false"
    assert first["statusHidden"] is False
    assert first["statusWarning"] == "true"
    assert "No se pudo iniciar la voz" in first["statusText"]
    assert first["helpOpen"] is True
    assert first["network"] == []


def test_selection_modules_never_trigger_speech() -> None:
    filenames = ("board.js", "navigation.js", "keyboard.js", "grid-engine.js")
    for filename in filenames:
        source = (ROOT / "static" / "js" / filename).read_text(encoding="utf-8")
        for forbidden in (
            "speechSynthesis",
            "SpeechSynthesisUtterance",
            "CruciLocalSpeech",
            ".speak(",
        ):
            assert forbidden not in source
