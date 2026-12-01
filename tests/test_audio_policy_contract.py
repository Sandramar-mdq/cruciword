from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
JS = ROOT / "static" / "js"

NODE_HARNESS = r'''
const fs = require("fs");
const vm = require("vm");
const path = require("path");

const payload = JSON.parse(process.argv[1]);
const jsDir = process.argv[2];
const network = [];
const counters = {
  speechGetVoices: 0,
  speechSpeak: 0,
  speechCancel: 0,
  utterance: 0,
  audioContext: 0,
  webkitAudioContext: 0,
  createGain: 0,
  createOscillator: 0,
  resume: 0,
  connect: 0,
  start: 0,
  stop: 0
};
const spoken = [];
let cancelled = 0;
const loaded = [];
const skipped = [];

function blocked(name) {
  return function () {
    network.push(name);
    throw new Error("blocked:" + name);
  };
}

function makeClassList() {
  const values = new Set();
  return {
    add: function (name) { values.add(name); },
    remove: function () {
      Array.prototype.slice.call(arguments).forEach(function (name) { values.delete(name); });
    },
    toggle: function (name, force) {
      if (force === true) { values.add(name); return true; }
      if (force === false) { values.delete(name); return false; }
      if (values.has(name)) { values.delete(name); return false; }
      values.add(name); return true;
    },
    contains: function (name) { return values.has(name); }
  };
}

function makeNode(tag) {
  const attrs = {};
  const listeners = {};
  const children = [];
  const node = {
    tagName: String(tag || "div").toUpperCase(),
    nodeName: String(tag || "div").toUpperCase(),
    children: children,
    childNodes: children,
    style: { setProperty: function () {} },
    dataset: {},
    className: "",
    textContent: "",
    innerHTML: "",
    hidden: false,
    disabled: false,
    open: false,
    value: "",
    classList: makeClassList(),
    ownerDocument: null,
    parentNode: null,
    setAttribute: function (name, value) {
      const v = String(value);
      attrs[name] = v;
      if (name === "id") { node.id = v; }
      if (name.indexOf("data-") === 0) {
        const key = name.slice(5).replace(/-([a-z])/g, function (_, c) { return c.toUpperCase(); });
        node.dataset[key] = v;
      }
      if (name === "open") { node.open = true; }
    },
    getAttribute: function (name) {
      return Object.prototype.hasOwnProperty.call(attrs, name) ? attrs[name] : null;
    },
    hasAttribute: function (name) {
      return Object.prototype.hasOwnProperty.call(attrs, name);
    },
    removeAttribute: function (name) {
      delete attrs[name];
      if (name === "open") { node.open = false; }
    },
    addEventListener: function (type, handler) {
      listeners[type] = listeners[type] || [];
      listeners[type].push(handler);
    },
    removeEventListener: function (type, handler) {
      listeners[type] = (listeners[type] || []).filter(function (h) { return h !== handler; });
    },
    dispatchEvent: function (event) {
      const type = event && event.type ? event.type : String(event);
      const ev = typeof event === "string" ? { type: event } : event;
      ev.target = ev.target || node;
      ev.currentTarget = node;
      if (!ev.preventDefault) { ev.preventDefault = function () {}; }
      if (!ev.stopPropagation) { ev.stopPropagation = function () {}; }
      (listeners[type] || []).slice().forEach(function (handler) { handler(ev); });
      return true;
    },
    dispatch: function (type, extra) {
      return node.dispatchEvent(Object.assign({ type: type }, extra || {}));
    },
    appendChild: function (child) {
      child.parentNode = node;
      child.ownerDocument = node.ownerDocument;
      children.push(child);
      return child;
    },
    removeChild: function (child) {
      const idx = children.indexOf(child);
      if (idx >= 0) { children.splice(idx, 1); child.parentNode = null; }
      return child;
    },
    querySelector: function (selector) {
      return queryAll(node, selector)[0] || null;
    },
    querySelectorAll: function (selector) {
      return queryAll(node, selector);
    },
    closest: function (selector) {
      let cur = node;
      while (cur) {
        if (matches(cur, selector)) { return cur; }
        cur = cur.parentNode;
      }
      return null;
    },
    focus: function () { if (node.ownerDocument) { node.ownerDocument.activeElement = node; } },
    click: function () { node.dispatch("click"); },
    showModal: function () { node.open = true; attrs.open = ""; },
    close: function () { node.open = false; delete attrs.open; }
  };
  return node;
}

function matches(node, selector) {
  if (!node || !node.getAttribute) { return false; }
  if (selector.charAt(0) === "[") {
    const inner = selector.slice(1, -1);
    const eq = inner.indexOf("=");
    if (eq < 0) { return node.getAttribute(inner) !== null; }
    const name = inner.slice(0, eq);
    const value = inner.slice(eq + 1).replace(/^"/, "").replace(/"$/, "");
    return node.getAttribute(name) === value;
  }
  return false;
}

function queryAll(rootNode, selector) {
  const out = [];
  function walk(n) {
    (n.children || []).forEach(function (child) {
      if (matches(child, selector)) { out.push(child); }
      walk(child);
    });
  }
  walk(rootNode);
  return out;
}

const body = makeNode("body");
const documentListeners = {};
const document = {
  body: body,
  readyState: payload.readyState || "complete",
  activeElement: body,
  addEventListener: function (type, handler) {
    documentListeners[type] = documentListeners[type] || [];
    documentListeners[type].push(handler);
  },
  removeEventListener: function (type, handler) {
    documentListeners[type] = (documentListeners[type] || []).filter(function (h) { return h !== handler; });
  },
  dispatchEvent: function (event) {
    const type = event.type || event;
    (documentListeners[type] || []).slice().forEach(function (handler) { handler(event); });
    return true;
  },
  createElement: function (tag) {
    const node = makeNode(tag);
    node.ownerDocument = document;
    return node;
  },
  createTextNode: function (text) {
    return { nodeType: 3, textContent: String(text), parentNode: null };
  },
  getElementById: function (id) {
    return queryAll(body, '[id="' + id + '"]')[0] || null;
  },
  querySelector: function (selector) {
    if (selector === "body") { return body; }
    return queryAll(body, selector)[0] || null;
  },
  querySelectorAll: function (selector) {
    return queryAll(body, selector);
  }
};
body.ownerDocument = document;

function makeCell(row, col, index, letter) {
  const letterNode = { textContent: letter || "" };
  const cell = makeNode("div");
  cell.setAttribute("data-row", String(row));
  cell.setAttribute("data-col", String(col));
  cell.setAttribute("data-cell-index", String(index));
  cell.querySelector = function (selector) {
    if (selector === ".cw-cell__letter") { return letterNode; }
    return queryAll(cell, selector)[0] || null;
  };
  return cell;
}

const gridNode = makeNode("div");
gridNode.setAttribute("data-board-grid", "");
const cells = [
  makeCell(0,0,0,"A"), makeCell(0,1,1,"P"), makeCell(0,2,2,"L"), makeCell(0,3,3,"E"),
  makeCell(1,0,4,"P"), makeCell(2,0,5,""), makeCell(3,0,6,"P"), makeCell(4,0,7,"L"), makeCell(5,0,8,"E"), makeCell(6,0,9,"")
];
cells.forEach(function (c) { gridNode.appendChild(c); });
gridNode.querySelectorAll = function (selector) {
  if (selector === "[data-cell-index]") { return cells; }
  return queryAll(gridNode, selector);
};
gridNode.querySelector = function (selector) {
  if (selector.indexOf('[data-row="') === 0) {
    const rowM = /data-row="(\d+)"/.exec(selector);
    const colM = /data-col="(\d+)"/.exec(selector);
    if (rowM && colM) {
      return cells.find(function (c) { return c.getAttribute("data-row") === rowM[1] && c.getAttribute("data-col") === colM[1]; }) || null;
    }
  }
  return queryAll(gridNode, selector)[0] || null;
};

const clueListNode = makeNode("ul"); clueListNode.setAttribute("data-clue-list", "");
const checkStatus = makeNode("div"); checkStatus.setAttribute("data-check-status", "");
const scoreStatus = makeNode("div"); scoreStatus.setAttribute("data-score-status", "");
const clueText = makeNode("div"); clueText.setAttribute("data-clue-text", ""); clueText.textContent = "A round fruit that grows on a tree.";
clueText.setAttribute("data-clue-audio-text", "A round fruit that grows on a tree. red fruit");
clueText.setAttribute("data-clue-definition", "A round fruit that grows on a tree.");
clueText.setAttribute("data-clue-example", "red fruit");
clueText.setAttribute("data-clue-key", "1_across");
const clueNumberNode = makeNode("div"); clueNumberNode.setAttribute("data-clue-number", "");
const clueCopy = makeNode("div"); clueCopy.setAttribute("data-clue-copy", "");
const clueExample = makeNode("div"); clueExample.setAttribute("data-clue-example", "");
const levelSelect = makeNode("select"); levelSelect.setAttribute("data-level-select", "");
const puzzleSelect = makeNode("select"); puzzleSelect.setAttribute("data-puzzle-select", "");

const audioBtn = makeNode("button");
audioBtn.setAttribute("data-clue-audio", "");
audioBtn.setAttribute("aria-pressed", "false");
audioBtn.textContent = "ESCUCHAR PISTA";

const soundBtn = makeNode("button");
soundBtn.setAttribute("data-sound-toggle", "");
soundBtn.setAttribute("aria-pressed", "true");
const soundLabel = makeNode("span"); soundLabel.setAttribute("data-sound-toggle-label", ""); soundLabel.textContent = "SONIDO SILENCIADO";
const mutedIcon = makeNode("span"); mutedIcon.className = "cw-sound-icon--muted"; mutedIcon.hidden = false;
const soundIcon = makeNode("span"); soundIcon.className = "cw-sound-icon--on"; soundIcon.hidden = true;
soundBtn.appendChild(soundLabel); soundBtn.appendChild(mutedIcon); soundBtn.appendChild(soundIcon);

const summaryDialog = makeNode("dialog"); summaryDialog.setAttribute("data-summary-dialog", "");
const summaryMessage = makeNode("p"); summaryMessage.setAttribute("data-summary-message", "");
const summaryScore = makeNode("p"); summaryScore.setAttribute("data-summary-score", "");
const summaryWords = makeNode("ul"); summaryWords.setAttribute("data-summary-words", "");
const summaryStatus = makeNode("p"); summaryStatus.setAttribute("data-summary-status", "");
const summaryReplay = makeNode("button"); summaryReplay.setAttribute("data-summary-replay", "");
const summaryClose = makeNode("button"); summaryClose.setAttribute("data-summary-close", "");
summaryDialog.appendChild(summaryMessage); summaryDialog.appendChild(summaryScore);
summaryDialog.appendChild(summaryWords); summaryDialog.appendChild(summaryStatus);
summaryDialog.appendChild(summaryReplay); summaryDialog.appendChild(summaryClose);

const board = makeNode("section");
board.setAttribute("data-demo-board", "");
board.setAttribute("data-puzzle-id", "7");
[gridNode, clueListNode, levelSelect, puzzleSelect, clueText, clueNumberNode, clueCopy, clueExample, checkStatus, scoreStatus].forEach(function (n) { board.appendChild(n); });
body.appendChild(board);
body.appendChild(audioBtn);
body.appendChild(soundBtn);
body.appendChild(summaryDialog);

const storageData = Object.assign({}, payload.storage || {});
const localStorage = {
  getItem: function (key) { return Object.prototype.hasOwnProperty.call(storageData, key) ? storageData[key] : null; },
  setItem: function (key, value) { storageData[key] = String(value); },
  removeItem: function (key) { delete storageData[key]; }
};

function FakeSpeechSynthesisUtterance(text) {
  counters.utterance += 1;
  this.text = String(text);
  this.lang = "";
  this.rate = 1;
  this.voice = null;
  this.onstart = null;
  this.onend = null;
  this.onerror = null;
}
const speechSynthesis = {
  getVoices: function () { counters.speechGetVoices += 1; return payload.voices || [{ name: "American", lang: "en-US" }]; },
  speak: function (utterance) { counters.speechSpeak += 1; spoken.push({ text: utterance.text, lang: utterance.lang, rate: utterance.rate }); },
  cancel: function () { counters.speechCancel += 1; cancelled += 1; },
  speaking: false,
  pending: false
};

function makeGainNode() {
  const gain = { value: 1, calls: [] };
  gain.setValueAtTime = function (v, t) { gain.calls.push(["set", v, t]); gain.value = v; };
  gain.linearRampToValueAtTime = function (v, t) { gain.calls.push(["linear", v, t]); gain.value = v; };
  gain.exponentialRampToValueAtTime = function (v, t) { gain.calls.push(["exp", v, t]); gain.value = v; };
  gain.cancelScheduledValues = function (t) { gain.calls.push(["cancel", null, t]); };
  return { gain: gain, connect: function () { counters.connect += 1; } };
}
function makeOscNode() {
  const freq = { value: 440 };
  return {
    type: "sine",
    frequency: freq,
    connect: function () { counters.connect += 1; },
    start: function () { counters.start += 1; },
    stop: function () { counters.stop += 1; }
  };
}
function FakeAudioContext() {
  counters.audioContext += 1;
  this.currentTime = 0;
  this.state = "suspended";
  this.destination = { name: "destination" };
  this.createGain = function () { counters.createGain += 1; return makeGainNode(); };
  this.createOscillator = function () { counters.createOscillator += 1; return makeOscNode(); };
  this.resume = function () { counters.resume += 1; this.state = "running"; return Promise.resolve(); };
}
function FakeWebkitAudioContext() { counters.webkitAudioContext += 1; FakeAudioContext.call(this); counters.audioContext -= 1; }
FakeWebkitAudioContext.prototype = Object.create(FakeAudioContext.prototype);

const windowListeners = {};
const windowObj = {
  document: document,
  localStorage: localStorage,
  navigator: { onLine: true, sendBeacon: blocked("sendBeacon") },
  location: { origin: "http://localhost" },
  CustomEvent: function (type, init) { this.type = type; this.detail = init && init.detail ? init.detail : {}; },
  Event: function (type) { this.type = type; },
  addEventListener: function (type, handler) { windowListeners[type] = windowListeners[type] || []; windowListeners[type].push(handler); },
  removeEventListener: function (type, handler) { windowListeners[type] = (windowListeners[type] || []).filter(function (h) { return h !== handler; }); },
  dispatchEvent: function (event) { (windowListeners[event.type] || []).slice().forEach(function (h) { h(event); }); return true; },
  setTimeout: function (fn) { if (typeof fn === "function") { fn(); } return 0; },
  clearTimeout: function () {},
  requestAnimationFrame: function (fn) { if (typeof fn === "function") { fn(0); } return 0; },
  matchMedia: function () { return { matches: false, addEventListener: function () {}, removeEventListener: function () {} }; },
  speechSynthesis: speechSynthesis,
  SpeechSynthesisUtterance: FakeSpeechSynthesisUtterance,
  AudioContext: FakeAudioContext,
  webkitAudioContext: FakeWebkitAudioContext,
  fetch: blocked("fetch"),
  XMLHttpRequest: function () { blocked("XMLHttpRequest")(); },
  WebSocket: function () { blocked("WebSocket")(); },
  EventSource: function () { blocked("EventSource")(); },
  Audio: function () { blocked("Audio")(); }
};
if (payload.omitSpeech) { delete windowObj.speechSynthesis; delete windowObj.SpeechSynthesisUtterance; }
if (payload.omitAudio) { delete windowObj.AudioContext; delete windowObj.webkitAudioContext; }

const context = windowObj;
context.window = windowObj;
context.globalThis = windowObj;
context.document = document;
context.navigator = windowObj.navigator;
context.localStorage = localStorage;
context.console = console;
context.Promise = Promise;
context.JSON = JSON;
context.Date = Date;
context.Math = Math;
context.Array = Array;
context.Object = Object;
context.String = String;
context.Number = Number;
context.Boolean = Boolean;
context.RegExp = RegExp;
context.Error = Error;
context.setTimeout = windowObj.setTimeout;
context.clearTimeout = windowObj.clearTimeout;
context.requestAnimationFrame = windowObj.requestAnimationFrame;
context.CustomEvent = windowObj.CustomEvent;
context.Event = windowObj.Event;
context.fetch = windowObj.fetch;
context.XMLHttpRequest = windowObj.XMLHttpRequest;
context.WebSocket = windowObj.WebSocket;
context.EventSource = windowObj.EventSource;
context.Audio = windowObj.Audio;
context.AudioContext = windowObj.AudioContext;
context.webkitAudioContext = windowObj.webkitAudioContext;
context.SpeechSynthesisUtterance = windowObj.SpeechSynthesisUtterance;
context.speechSynthesis = windowObj.speechSynthesis;

function loadModule(name) {
  const file = path.join(jsDir, name);
  if (!fs.existsSync(file)) { skipped.push(name + ":missing"); return; }
  const code = fs.readFileSync(file, "utf8");
  try {
    vm.runInNewContext(code, context, { filename: file });
    loaded.push(name);
  } catch (error) {
    skipped.push(name + ":" + String(error && error.message ? error.message : error));
  }
}

(payload.modules || []).forEach(loadModule);

function snapshot() {
  return {
    counters: Object.assign({}, counters),
    spoken: spoken.slice(),
    cancelled: cancelled,
    network: network.slice(),
    loaded: loaded.slice(),
    skipped: skipped.slice(),
    storage: Object.assign({}, storageData)
  };
}

function fireDocument(type) {
  (documentListeners[type] || []).slice().forEach(function (h) { h({ type: type, target: document }); });
}
function fireWindow(type) {
  (windowListeners[type] || []).slice().forEach(function (h) { h({ type: type, target: windowObj }); });
}

const snapshots = {};
snapshots.afterLoad = snapshot();
if (payload.fireDomContentLoaded) { fireDocument("DOMContentLoaded"); }
if (payload.fireLoad) { fireWindow("load"); }
snapshots.afterIdle = snapshot();

(payload.actions || []).forEach(function (action) {
  if (action.type === "clickSelector") {
    const node = document.querySelector(action.selector) || board.querySelector(action.selector) || body.querySelector(action.selector);
    if (node) { node.dispatch("click", action.event || {}); }
  }
  if (action.type === "call") {
    const parts = action.path.split(".");
    let obj = context;
    for (let i = 0; i < parts.length - 1; i += 1) { obj = obj ? obj[parts[i]] : null; }
    const fn = obj ? obj[parts[parts.length - 1]] : null;
    if (typeof fn === "function") { fn.apply(obj, action.args || []); }
  }
});
snapshots.afterActions = snapshot();
console.log(JSON.stringify(snapshots));
'''


def run_contract(payload: dict[str, Any]) -> dict[str, Any]:
    process = subprocess.run(
        ["node", "-e", NODE_HARNESS, json.dumps(payload), str(JS)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert process.returncode == 0, process.stderr or process.stdout
    return json.loads(process.stdout)


def zero_counters(snapshot: dict[str, Any]) -> None:
    counters = snapshot["counters"]
    assert counters["speechGetVoices"] == 0
    assert counters["speechSpeak"] == 0
    assert counters["speechCancel"] == 0
    assert counters["utterance"] == 0
    assert counters["audioContext"] == 0
    assert counters["webkitAudioContext"] == 0
    assert counters["createGain"] == 0
    assert counters["createOscillator"] == 0
    assert counters["resume"] == 0
    assert counters["connect"] == 0
    assert counters["start"] == 0
    assert counters["stop"] == 0
    assert snapshot["network"] == []


BASE_MODULES = [
    "storage.js",
    "localSpeechService.js",
    "ambientAudioService.js",
    "achievementCalculator.js",
    "progressSyncService.js",
    "postGameSummary.js",
    "audio.js",
    "ambientAudioControls.js",
    "board.js",
    "app.js",
]


def test_no_audio_emission_on_load_or_idle() -> None:
    result = run_contract(
        {
            "modules": BASE_MODULES,
            "storage": {"cruciword:clues-audio": "true", "cruciword_audio_muted": "false"},
            "fireDomContentLoaded": True,
            "fireLoad": True,
            "idleTicks": 5,
        }
    )
    zero_counters(result["afterLoad"])
    zero_counters(result["afterIdle"])


def test_persisted_audio_flags_do_not_emit_on_load() -> None:
    result = run_contract(
        {
            "modules": ["storage.js", "localSpeechService.js", "ambientAudioService.js", "audio.js", "ambientAudioControls.js"],
            "storage": {"cruciword:clues-audio": "true", "cruciword_audio_muted": "false"},
            "fireDomContentLoaded": True,
            "fireLoad": True,
            "idleTicks": 2,
        }
    )
    zero_counters(result["afterIdle"])


def test_explicit_clue_audio_click_speaks_once() -> None:
    result = run_contract(
        {
            "modules": ["storage.js", "localSpeechService.js", "audio.js"],
            "fireDomContentLoaded": True,
            "actions": [{"type": "clickSelector", "selector": "[data-clue-audio]"}],
        }
    )
    zero_counters(result["afterIdle"])
    counters = result["afterActions"]["counters"]
    assert counters["speechSpeak"] == 1
    assert counters["speechCancel"] == 1
    assert counters["utterance"] == 1
    assert counters["audioContext"] == 0
    assert result["afterActions"]["network"] == []


def test_explicit_summary_replay_speaks_words() -> None:
    result = run_contract(
        {
            "modules": ["localSpeechService.js", "postGameSummary.js"],
            "fireDomContentLoaded": True,
            "actions": [
                {"type": "call", "path": "window.CruciPostGameSummary.open", "args": [{"message": "Bien", "totalPoints": 100, "words": [{"word": "APPLE"}, {"word": "HOUSE"}]}]},
                {"type": "clickSelector", "selector": "[data-summary-replay]"},
            ],
        }
    )
    counters = result["afterActions"]["counters"]
    assert counters["speechSpeak"] >= 1
    assert counters["utterance"] >= 1
    assert counters["audioContext"] == 0
    spoken_text = " ".join(item["text"] for item in result["afterActions"]["spoken"])
    assert "APPLE" in spoken_text
    assert "HOUSE" in spoken_text


def test_muted_ambient_explicit_actions_create_no_nodes() -> None:
    result = run_contract(
        {
            "modules": ["storage.js", "ambientAudioService.js"],
            "storage": {"cruciword_audio_muted": "true"},
            "actions": [
                {"type": "call", "path": "window.CruciAmbientAudio.unlock"},
                {"type": "call", "path": "window.CruciAmbientAudio.playClueClick"},
                {"type": "call", "path": "window.CruciAmbientAudio.playCompletion"},
            ],
        }
    )
    counters = result["afterActions"]["counters"]
    assert counters["audioContext"] == 0
    assert counters["webkitAudioContext"] == 0
    assert counters["createGain"] == 0
    assert counters["createOscillator"] == 0
    assert counters["resume"] == 0
    assert counters["connect"] == 0
    assert counters["start"] == 0
    assert counters["stop"] == 0


def test_audio_related_js_has_no_external_media_or_network() -> None:
    sources = [
        JS / "localSpeechService.js",
        JS / "ambientAudioService.js",
        JS / "audio.js",
        JS / "ambientAudioControls.js",
        JS / "postGameSummary.js",
    ]
    forbidden = ["fetch(", "XMLHttpRequest", "WebSocket", "EventSource", "sendBeacon", "new Audio", ".mp3", ".wav", "https://", "http://", "decodeAudioData"]
    for source in sources:
        text = source.read_text(encoding="utf-8")
        for token in forbidden:
            assert token not in text, f"{source.name} contains {token}"
