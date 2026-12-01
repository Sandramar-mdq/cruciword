from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

SOURCE = Path(__file__).resolve().parents[1] / "static" / "js" / "postGameSummary.js"

NODE_HARNESS = r"""
const fs = require("fs");
const vm = require("vm");

const source = fs.readFileSync(process.argv[1], "utf8");
const payload = JSON.parse(process.argv[2]);
let focused = "body";
let opened = 0;
let closed = 0;
let selected = 0;
let selection = [];
const speechCalls = [];
let stops = 0;
const browserSpeech = { speak: 0, cancel: 0, utterance: 0, getVoices: 0 };
const webAudio = { contexts: 0, gains: 0, oscillators: 0, resumes: 0, connects: 0, starts: 0, stops: 0 };

function makeElement(name) {
  const attributes = {};
  const listeners = {};
  return {
    name: name,
    textContent: "",
    innerHTML: "",
    value: "",
    hidden: false,
    children: [],
    open: false,
    setAttribute: function (key, value) {
      attributes[key] = value;
      if (key === "open") { this.open = true; }
    },
    getAttribute: function (key) {
      return Object.prototype.hasOwnProperty.call(attributes, key) ? attributes[key] : null;
    },
    hasAttribute: function (key) {
      return Object.prototype.hasOwnProperty.call(attributes, key);
    },
    removeAttribute: function (key) {
      delete attributes[key];
      if (key === "open") { this.open = false; }
    },
    addEventListener: function (type, handler) { listeners[type] = handler; },
    dispatch: function (type) {
      if (listeners[type]) { listeners[type](); }
    },
    focus: function () { focused = name; },
    showModal: function () { opened += 1; this.open = true; },
    close: function () { closed += 1; this.open = false; },
    appendChild: function (child) { this.children.push(child); return child; },
    select: function () { selected += 1; },
    setSelectionRange: function (start, end) { selection = [start, end]; }
  };
}

const elements = {
  dialog: makeElement("dialog"),
  message: makeElement("message"),
  score: makeElement("score"),
  words: makeElement("words"),
  status: makeElement("status"),
  replay: makeElement("replay"),
  close: makeElement("close"),
  invite: makeElement("invite"),
  story: makeElement("story"),
  fallback: makeElement("fallback")
};

const selectors = {
  "[data-summary-dialog]": elements.dialog,
  "[data-summary-message]": elements.message,
  "[data-summary-score]": elements.score,
  "[data-summary-words]": elements.words,
  "[data-summary-status]": elements.status,
  "[data-summary-replay]": elements.replay,
  "[data-summary-close]": elements.close,
  "[data-share-invite]": elements.invite,
  "[data-share-story]": elements.story,
  "[data-share-fallback]": elements.fallback
};

const document = {
  activeElement: { focus: function () { focused = "previous"; } },
  querySelector: function (selector) { return selectors[selector] || null; },
  createElement: function () { return makeElement("li"); }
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

const speech = {
  speak: function (text, options) {
    speechCalls.push({ text: text, options: options });
    return payload.speechSupported !== false;
  },
  stop: function () { stops += 1; }
};

const clipboardTexts = [];
const clipboard = {
  writeText: function (text) {
    clipboardTexts.push(text);
    if (payload.clipboardThrows) { throw new Error("blocked"); }
    if (payload.clipboardRejects) { return Promise.reject(new Error("denied")); }
    return Promise.resolve();
  }
};
const navigatorMock = payload.omitClipboard ? {} : { clipboard: clipboard };

const context = {
  document: document,
  navigator: navigatorMock,
  location: { origin: payload.origin || "https://cruciword.example" },
  Promise: Promise,
  CruciLocalSpeech: speech,
  console: console,
  SpeechSynthesisUtterance: FakeUtterance,
  speechSynthesis: {
    getVoices: function () { browserSpeech.getVoices += 1; return []; },
    speak: function () { browserSpeech.speak += 1; },
    cancel: function () { browserSpeech.cancel += 1; }
  },
  AudioContext: FakeAudioContext,
  webkitAudioContext: FakeAudioContext,
  window: {}
};
context.window = context;

vm.runInNewContext(source, context);
const panel = context.CruciPostGameSummary;
panel.open(payload.summary);
const afterOpen = {
  browserSpeech: Object.assign({}, browserSpeech),
  webAudio: Object.assign({}, webAudio),
  speechCalls: speechCalls.length,
  stops: stops
};

if (payload.action === "replay") { elements.replay.dispatch("click"); }
if (payload.action === "close") { elements.close.dispatch("click"); }
if (payload.action === "cancel") { elements.dialog.dispatch("cancel"); }
if (payload.action === "share-invite") { elements.invite.dispatch("click"); }
if (payload.action === "share-story") { elements.story.dispatch("click"); }

Promise.resolve().then(function () {
console.log(JSON.stringify({
  opened: opened,
  closed: closed,
  focused: focused,
  message: elements.message.textContent,
  score: elements.score.textContent,
  words: elements.words.children.map(function (child) { return child.textContent; }),
  status: elements.status.textContent,
  speechCalls: speechCalls,
  stops: stops,
  isOpen: panel.isOpen(),
  storedWords: panel.getWords(),
  browserSpeech: browserSpeech,
  webAudio: webAudio,
  afterOpen: afterOpen,
  clipboardTexts: clipboardTexts,
  fallback: {
    value: elements.fallback.value,
    hidden: elements.fallback.hidden,
    selected: selected,
    selection: selection
  }
}));
});
"""


SUMMARY = {
    "message": "¡Qué trabajo tan bonito! Estas palabras ya están contigo.",
    "totalPoints": 285,
    "words": [
        {"clueKey": "1_across", "word": "APPLE", "points": 95},
        {"clueKey": "2_down", "word": "HOUSE", "points": 85},
    ],
    "level": "B1",
    "title": "Viaje y memoria",
    "hintsUsed": 2,
    "elapsedSeconds": 185,
}

ORIGIN = "https://cruciword.example"

INVITE_TEXT = (
    "¿Podés salir a jugar un rato? 🚪\n"
    "Entrá a despejarte (y despabilar las neuronas 🧠⚡), es gratis:\n\n"
    "🧩 Nivel B1\n"
    "⏱️ Tiempo: 03:05 | 💡 Pistas: 2\n\n"
    + ORIGIN
)

STORY_TEXT = (
    "¡Salí a jugar y lo pasé re lindo!\n"
    "Resolví el CruciWord. Me entretiene, voy fijando palabras en inglés y de paso "
    "muevo un poco las neuronas. 🧠⚡\n\n"
    "🧩 Nivel Viaje y memoria\n"
    "⏱️ Tiempo: 03:05 | 💡 Pistas usadas: 2\n\n"
    "Si quieren despejarse un rato y mover la cabeza, pasen por acá, es gratis: "
    + ORIGIN
)


def run_panel(
    action: str = "open",
    speech_supported: bool = True,
    clipboard_rejects: bool = False,
    clipboard_throws: bool = False,
    omit_clipboard: bool = False,
) -> dict[str, Any]:
    process = subprocess.run(
        [
            "node",
            "-e",
            NODE_HARNESS,
            str(SOURCE),
            json.dumps(
                {
                    "summary": SUMMARY,
                    "action": action,
                    "speechSupported": speech_supported,
                    "origin": ORIGIN,
                    "clipboardRejects": clipboard_rejects,
                    "clipboardThrows": clipboard_throws,
                    "omitClipboard": omit_clipboard,
                }
            ),
        ],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert process.returncode == 0, process.stderr
    return json.loads(process.stdout)


def test_open_populates_summary_and_moves_focus_without_speaking() -> None:
    result = run_panel()

    assert result["opened"] == 1
    assert result["isOpen"] is True
    assert result["message"] == SUMMARY["message"]
    assert result["score"] == "285 puntos de logro"
    assert result["words"] == ["APPLE", "HOUSE"]
    assert result["focused"] == "replay"
    assert result["speechCalls"] == []
    assert result["status"] == ""
    assert result["afterOpen"]["speechCalls"] == 0
    assert result["afterOpen"]["stops"] == 0
    assert result["afterOpen"]["browserSpeech"] == {"speak": 0, "cancel": 0, "utterance": 0, "getVoices": 0}
    assert result["afterOpen"]["webAudio"] == {"contexts": 0, "gains": 0, "oscillators": 0, "resumes": 0, "connects": 0, "starts": 0, "stops": 0}


def test_replay_button_speaks_only_after_explicit_click() -> None:
    result = run_panel("replay")

    assert result["afterOpen"]["speechCalls"] == 0
    assert result["afterOpen"]["browserSpeech"]["speak"] == 0
    assert result["speechCalls"] == [
        {
            "text": "APPLE. HOUSE.",
            "options": {"rate": "normal"},
        }
    ]
    assert result["status"] == "Escuchando las palabras…"
    assert result["stops"] == 1
    assert result["browserSpeech"]["speak"] == 0
    assert result["browserSpeech"]["cancel"] == 0
    assert result["webAudio"]["contexts"] == 0
    assert result["webAudio"]["gains"] == 0
    assert result["webAudio"]["oscillators"] == 0


def test_close_stops_speech_and_returns_focus() -> None:
    result = run_panel("close")

    assert result["closed"] == 1
    assert result["isOpen"] is False
    assert result["focused"] == "previous"
    assert result["stops"] == 1
    assert result["storedWords"] == []
    assert result["speechCalls"] == []
    assert result["browserSpeech"]["speak"] == 0
    assert result["webAudio"]["contexts"] == 0


def test_cancel_stops_speech_and_restores_focus() -> None:
    result = run_panel("cancel")

    assert result["stops"] == 1
    assert result["focused"] == "previous"
    assert result["storedWords"] == []
    assert result["speechCalls"] == []
    assert result["browserSpeech"]["speak"] == 0
    assert result["webAudio"]["contexts"] == 0


def test_replay_without_speech_support_shows_friendly_status() -> None:
    result = run_panel("replay", speech_supported=False)

    assert result["status"] == "La pronunciación no está disponible ahora."
    assert result["speechCalls"][0]["text"] == "APPLE. HOUSE."


def test_share_invite_copies_exact_text_and_stops_voice() -> None:
    result = run_panel("share-invite")

    assert result["clipboardTexts"] == [INVITE_TEXT]
    assert result["stops"] == 1
    assert result["status"] == "Texto copiado. Ya podés compartirlo."
    assert result["fallback"]["hidden"] is True
    assert result["fallback"]["value"] == ""
    assert result["fallback"]["selected"] == 0


def test_share_story_copies_exact_text_and_stops_voice() -> None:
    result = run_panel("share-story")

    assert result["clipboardTexts"] == [STORY_TEXT]
    assert result["stops"] == 1
    assert result["status"] == "Texto copiado. Ya podés compartirlo."
    assert result["fallback"]["hidden"] is True


def test_share_uses_visible_selected_textarea_when_clipboard_rejects() -> None:
    result = run_panel("share-invite", clipboard_rejects=True)

    assert result["clipboardTexts"] == [INVITE_TEXT]
    assert result["fallback"]["hidden"] is False
    assert result["fallback"]["value"] == INVITE_TEXT
    assert result["fallback"]["selected"] == 1
    utf16_length = len(INVITE_TEXT.encode("utf-16-le")) // 2
    assert result["fallback"]["selection"] == [0, utf16_length]
    assert "Seleccioná el texto" in result["status"]
    assert result["stops"] == 1


def test_share_uses_fallback_when_clipboard_write_throws() -> None:
    result = run_panel("share-story", clipboard_throws=True)

    assert result["clipboardTexts"] == [STORY_TEXT]
    assert result["fallback"]["hidden"] is False
    assert result["fallback"]["value"] == STORY_TEXT
    assert result["stops"] == 1


def test_share_uses_fallback_when_clipboard_api_is_missing() -> None:
    result = run_panel("share-invite", omit_clipboard=True)

    assert result["clipboardTexts"] == []
    assert result["fallback"]["hidden"] is False
    assert result["fallback"]["value"] == INVITE_TEXT
    assert result["stops"] == 1
