from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

SOURCE = Path(__file__).resolve().parents[1] / "static" / "js" / "ambientAudioControls.js"

NODE_HARNESS = r"""
const fs = require("fs");
const vm = require("vm");
const source = fs.readFileSync(process.argv[1], "utf8");
const payload = JSON.parse(process.argv[2]);

const calls = { setMuted: [], unlock: [], sync: 0, isMuted: 0 };
let muted = payload.muted === true;
let supported = payload.supported !== false;

function makeClassList() {
  const values = new Set();
  return {
    add: function (n) { values.add(n); },
    remove: function () { Array.prototype.slice.call(arguments).forEach(function (n) { values.delete(n); }); },
    contains: function (n) { return values.has(n); }
  };
}
function makeNode(tag) {
  const attrs = {};
  const listeners = {};
  const node = {
    tagName: String(tag || "div").toUpperCase(),
    children: [],
    hidden: false,
    disabled: false,
    textContent: "",
    className: "",
    classList: makeClassList(),
    setAttribute: function (k, v) { attrs[k] = String(v); },
    getAttribute: function (k) { return Object.prototype.hasOwnProperty.call(attrs, k) ? attrs[k] : null; },
    hasAttribute: function (k) { return Object.prototype.hasOwnProperty.call(attrs, k); },
    removeAttribute: function (k) { delete attrs[k]; },
    addEventListener: function (t, h) { listeners[t] = listeners[t] || []; listeners[t].push(h); },
    dispatch: function (t) { (listeners[t] || []).slice().forEach(function (h) { h({ type: t, target: node, preventDefault: function () {} }); }); },
    appendChild: function (c) { node.children.push(c); c.parentNode = node; return c; },
    querySelector: function (selector) {
      if (selector === "[data-sound-toggle-label]") { return label; }
      if (selector === ".cw-sound-icon--muted") { return mutedIcon; }
      if (selector === ".cw-sound-icon--on") { return soundIcon; }
      return null;
    }
  };
  return node;
}

const button = makeNode("button");
button.setAttribute("data-sound-toggle", "");
const label = makeNode("span");
const mutedIcon = makeNode("span");
const soundIcon = makeNode("span");
button.children = [label, mutedIcon, soundIcon];

const document = {
  readyState: "complete",
  querySelector: function (selector) {
    if (selector === "[data-sound-toggle]") { return payload.noButton ? null : button; }
    return null;
  },
  createElement: function (tag) { return makeNode(tag); }
};

const ambient = {
  isSupported: function () { return supported; },
  isMuted: function () { calls.isMuted += 1; return muted; },
  setMuted: function (value) { calls.setMuted.push(value === true); muted = value === true; return muted; },
  unlock: function () { calls.unlock.push(true); return !muted; },
  sync: function () { calls.sync += 1; return muted; }
};

const context = {
  window: { CruciAmbientAudio: payload.noAmbient ? undefined : ambient },
  document: document,
  console: console
};
vm.runInNewContext(source, context);

const beforeClick = {
  ariaPressed: button.getAttribute("aria-pressed"),
  label: label.textContent,
  mutedHidden: mutedIcon.hidden,
  soundHidden: soundIcon.hidden,
  disabled: button.disabled
};

if (payload.clicks) {
  for (let i = 0; i < payload.clicks; i += 1) { button.dispatch("click"); }
}

console.log(JSON.stringify({
  beforeClick: beforeClick,
  afterClick: {
    ariaPressed: button.getAttribute("aria-pressed"),
    ariaLabel: button.getAttribute("aria-label"),
    label: label.textContent,
    mutedHidden: mutedIcon.hidden,
    soundHidden: soundIcon.hidden,
    disabled: button.disabled
  },
  calls: calls
}));
"""


def run_controls(payload: dict[str, Any]) -> dict[str, Any]:
    process = subprocess.run(
        ["node", "-e", NODE_HARNESS, str(SOURCE), json.dumps(payload)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert process.returncode == 0, process.stderr or process.stdout
    return json.loads(process.stdout)


def test_load_while_muted_does_not_call_setmuted_or_unlock() -> None:
    result = run_controls({"muted": True, "supported": True, "clicks": 0})
    assert result["calls"]["setMuted"] == []
    assert result["calls"]["unlock"] == []
    assert result["beforeClick"]["ariaPressed"] == "true"
    assert result["beforeClick"]["label"] == "SONIDO SILENCIADO"
    assert result["calls"]["sync"] == 1


def test_explicit_click_while_muted_unmutes_and_unlocks_once() -> None:
    result = run_controls({"muted": True, "supported": True, "clicks": 1})
    assert result["calls"]["setMuted"] == [False]
    assert result["calls"]["unlock"] == [True]
    assert result["afterClick"]["ariaPressed"] == "false"


def test_explicit_click_while_unmuted_mutes_without_unlock() -> None:
    result = run_controls({"muted": False, "supported": True, "clicks": 1})
    assert result["calls"]["setMuted"] == [True]
    assert result["calls"]["unlock"] == []
    assert result["afterClick"]["ariaPressed"] == "true"


def test_unsupported_ambient_disables_button_with_no_service_calls() -> None:
    result = run_controls({"muted": True, "supported": False, "clicks": 1})
    assert result["afterClick"]["disabled"] is True
    assert result["calls"]["setMuted"] == []
    assert result["calls"]["unlock"] == []
    assert result["calls"]["sync"] == 0
