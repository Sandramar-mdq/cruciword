from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

SERVICE = Path(__file__).resolve().parents[1] / "static" / "js" / "ambientAudioService.js"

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
globalThis.XMLHttpRequest = function () {
  network.push("XMLHttpRequest");
};
globalThis.WebSocket = function () {
  network.push("WebSocket");
};
globalThis.EventSource = function () {
  network.push("EventSource");
};
globalThis.Audio = function () {
  network.push("Audio");
};

const events = {
  contexts: 0,
  resumes: 0,
  createGain: 0,
  createOscillator: 0,
  connect: 0,
  start: 0,
  stop: 0,
  masterRampCalls: 0,
  masterRampTargets: [],
  storageWrites: [],
  values: {},
  context: null
};

function FakeParam(initial) {
  this.value = initial;
  this.calls = [];
}

FakeParam.prototype.setValueAtTime = function (value, time) {
  this.calls.push(["set", value, time]);
  this.value = value;
};
FakeParam.prototype.linearRampToValueAtTime = function (value, time) {
  this.calls.push(["linear", value, time]);
  this.value = value;
};
FakeParam.prototype.exponentialRampToValueAtTime = function (value, time) {
  this.calls.push(["exponential", value, time]);
  this.value = value;
};
FakeParam.prototype.cancelScheduledValues = function (time) {
  this.calls.push(["cancel", null, time]);
};

function FakeGain() {
  this.gain = new FakeParam(1);
  this.connections = [];
}

FakeGain.prototype.connect = function (node) {
  events.connect += 1;
  this.connections.push(node);
};

function FakeOscillator() {
  this.type = "sine";
  this.frequency = new FakeParam(440);
  this.connectedGain = null;
  this.startTime = null;
  this.stopTime = null;
}

FakeOscillator.prototype.connect = function (node) {
  events.connect += 1;
  this.connectedGain = node;
};
FakeOscillator.prototype.start = function (time) {
  events.start += 1;
  this.startTime = time;
};
FakeOscillator.prototype.stop = function (time) {
  events.stop += 1;
  this.stopTime = time;
};

function FakeAudioContext() {
  events.contexts += 1;
  events.context = this;
  this.currentTime = payload.currentTime || 0;
  this.state = "suspended";
  this.destination = { name: "destination" };
  this.gains = [];
  this.oscillators = [];
}

FakeAudioContext.prototype.createGain = function () {
  events.createGain += 1;
  const node = new FakeGain();
  if (this.gains.length === 0) {
    const originalRamp = node.gain.linearRampToValueAtTime.bind(node.gain);
    node.gain.linearRampToValueAtTime = function (value, time) {
      events.masterRampCalls += 1;
      events.masterRampTargets.push(value);
      return originalRamp(value, time);
    };
  }
  this.gains.push(node);
  return node;
};
FakeAudioContext.prototype.createOscillator = function () {
  events.createOscillator += 1;
  const node = new FakeOscillator();
  this.oscillators.push(node);
  return node;
};
FakeAudioContext.prototype.resume = function () {
  events.resumes += 1;
  this.state = "running";
  return Promise.resolve();
};

const localStorage = {
  getItem: function (key) {
    return Object.prototype.hasOwnProperty.call(events.values, key)
      ? events.values[key]
      : null;
  },
  setItem: function (key, value) {
    events.values[key] = value;
    events.storageWrites.push([key, value]);
  }
};

if (payload.initialValues && typeof payload.initialValues === "object") {
  Object.keys(payload.initialValues).forEach(function (key) {
    events.values[key] = payload.initialValues[key];
  });
}

const CruciStorage = {
  getAmbientMuted: function () {
    if (payload.storageThrows === true) {
      throw new Error("Storage no disponible");
    }
    const raw = localStorage.getItem("cruciword_audio_muted");
    return raw === null ? true : JSON.parse(raw) === true;
  },
  setAmbientMuted: function (value) {
    if (payload.storageThrows === true) {
      throw new Error("Storage no disponible");
    }
    localStorage.setItem("cruciword_audio_muted", JSON.stringify(value === true));
    return true;
  }
};

globalThis.window = {
  localStorage: localStorage,
  CruciStorage: CruciStorage
};
if (payload.supported !== false) {
  if (payload.webkitOnly === true) {
    globalThis.window.webkitAudioContext = FakeAudioContext;
  } else {
    globalThis.window.AudioContext = FakeAudioContext;
  }
}

const api = service.create(globalThis);
const results = (payload.calls || []).map(function (call) {
  if (call.method === "isSupported") {
    return api.isSupported();
  }
  if (call.method === "isMuted") {
    return api.isMuted();
  }
  if (call.method === "setMuted") {
    return api.setMuted(call.value);
  }
  if (call.method === "sync") {
    return api.sync();
  }
  if (call.method === "unlock") {
    return api.unlock();
  }
  if (call.method === "playClueClick") {
    return api.playClueClick();
  }
  if (call.method === "playCompletion") {
    return api.playCompletion();
  }
  throw new Error("Operación desconocida: " + call.method);
});

const context = events.context;
const oscillators = [];
if (context) {
  context.oscillators.forEach(function (oscillator) {
    oscillators.push({
      type: oscillator.type,
      frequency: oscillator.frequency.value,
      start: oscillator.startTime,
      stop: oscillator.stopTime,
      envelope: oscillator.connectedGain ? oscillator.connectedGain.gain.calls : []
    });
  });
}

console.log(
  JSON.stringify({
    results: results,
    contexts: events.contexts,
    resumes: events.resumes,
    createGain: events.createGain,
    createOscillator: events.createOscillator,
    connect: events.connect,
    start: events.start,
    stop: events.stop,
    masterRampCalls: events.masterRampCalls,
    masterRampTargets: events.masterRampTargets,
    storageWrites: events.storageWrites,
    values: events.values,
    oscillators: oscillators,
    network: network
  })
);
"""


def run_service(payload: dict[str, Any]) -> dict[str, Any]:
    process = subprocess.run(
        ["node", "-e", NODE_HARNESS, str(SERVICE), json.dumps(payload)],
        capture_output=True,
        text=True,
        check=False,
    )
    assert process.returncode == 0, process.stderr
    return json.loads(process.stdout)


def test_service_is_muted_by_default_and_silent_until_enabled() -> None:
    result = run_service(
        {
            "calls": [
                {"method": "isSupported"},
                {"method": "isMuted"},
                {"method": "unlock"},
                {"method": "playClueClick"},
                {"method": "playCompletion"},
            ]
        }
    )

    assert result["results"] == [True, True, False, False, False]
    assert result["contexts"] == 0
    assert result["oscillators"] == []
    assert result["network"] == []


def test_service_persists_exact_mute_key_and_plays_soft_clue_click() -> None:
    result = run_service(
        {
            "calls": [
                {"method": "setMuted", "value": False},
                {"method": "isMuted"},
                {"method": "playClueClick"},
            ]
        }
    )

    assert result["results"] == [False, False, True]
    assert result["storageWrites"] == [["cruciword_audio_muted", "false"]]
    assert result["contexts"] == 1
    assert len(result["oscillators"]) == 1
    click = result["oscillators"][0]
    assert click["type"] == "triangle"
    assert click["frequency"] == 190
    assert click["stop"] - click["start"] < 0.2
    assert click["envelope"][0][0] == "set"
    assert any(item[0] == "exponential" for item in click["envelope"])
    assert result["network"] == []


def test_service_plays_gentle_ascending_completion_chord() -> None:
    result = run_service(
        {
            "calls": [
                {"method": "setMuted", "value": False},
                {"method": "playCompletion"},
            ]
        }
    )

    assert result["results"] == [False, True]
    assert len(result["oscillators"]) == 3
    assert [item["type"] for item in result["oscillators"]] == ["sine"] * 3
    assert [item["frequency"] for item in result["oscillators"]] == [220, 277.18, 329.63]
    starts = [item["start"] for item in result["oscillators"]]
    assert starts == sorted(starts)
    assert starts[2] - starts[0] < 0.2
    assert all(item["stop"] - item["start"] < 0.5 for item in result["oscillators"])


def test_service_muting_stops_active_sound_and_prevents_new_sounds() -> None:
    result = run_service(
        {
            "calls": [
                {"method": "setMuted", "value": False},
                {"method": "playClueClick"},
                {"method": "setMuted", "value": True},
                {"method": "playClueClick"},
            ]
        }
    )

    assert result["results"] == [False, True, True, False]
    assert result["contexts"] == 1
    assert len(result["oscillators"]) == 1
    assert result["storageWrites"][-1] == ["cruciword_audio_muted", "true"]
    assert result["network"] == []


def test_service_degrades_gracefully_without_web_audio() -> None:
    result = run_service(
        {
            "supported": False,
            "calls": [
                {"method": "isSupported"},
                {"method": "setMuted", "value": False},
                {"method": "unlock"},
                {"method": "playClueClick"},
                {"method": "playCompletion"},
            ],
        }
    )

    assert result["results"] == [False, False, False, False, False]
    assert result["contexts"] == 0
    assert result["network"] == []


def test_service_supports_webkit_audio_context_prefix() -> None:
    result = run_service(
        {
            "webkitOnly": True,
            "calls": [
                {"method": "isSupported"},
                {"method": "setMuted", "value": False},
                {"method": "playClueClick"},
            ],
        }
    )

    assert result["results"][:2] == [True, False]
    assert result["results"][2] is True


def test_service_keeps_internal_mute_when_storage_throws() -> None:
    result = run_service(
        {
            "storageThrows": True,
            "calls": [
                {"method": "isMuted"},
                {"method": "setMuted", "value": False},
                {"method": "isMuted"},
                {"method": "playClueClick"},
            ],
        }
    )

    assert result["results"] == [True, False, False, True]
    assert result["storageWrites"] == []
    assert result["network"] == []


def test_service_has_no_external_audio_or_network_dependencies() -> None:
    source = SERVICE.read_text(encoding="utf-8")
    for forbidden in (
        "fetch(",
        "XMLHttpRequest",
        "WebSocket",
        "EventSource",
        "sendBeacon",
        "new Audio",
        "Audio(",
        ".mp3",
        ".wav",
        "https://",
        "http://",
        "decodeAudioData",
    ):
        assert forbidden not in source


def test_service_stored_unmuted_state_still_creates_no_context_at_construction() -> None:
    result = run_service(
        {
            "initialValues": {"cruciword_audio_muted": "false"},
            "calls": [
                {"method": "isMuted"},
                {"method": "sync"},
            ],
        }
    )

    assert result["results"] == [False, False]
    assert result["contexts"] == 0
    assert result["createGain"] == 0
    assert result["createOscillator"] == 0
    assert result["resumes"] == 0
    assert result["network"] == []


def test_service_unmute_then_remute_blocks_new_nodes_and_resume() -> None:
    result = run_service(
        {
            "calls": [
                {"method": "setMuted", "value": False},
                {"method": "playClueClick"},
                {"method": "setMuted", "value": True},
                {"method": "playClueClick"},
                {"method": "playCompletion"},
                {"method": "unlock"},
            ]
        }
    )

    assert result["results"][:4] == [False, True, True, False]
    assert result["results"][4] is False
    assert result["results"][5] is False
    assert result["createOscillator"] == 1
    assert result["createGain"] == 2
    assert result["start"] == 1
    assert result["stop"] == 1
    assert result["resumes"] == 1


def test_service_master_gain_ramps_to_zero_when_muting() -> None:
    result = run_service(
        {
            "calls": [
                {"method": "setMuted", "value": False},
                {"method": "playClueClick"},
                {"method": "setMuted", "value": True},
            ]
        }
    )

    assert result["contexts"] == 1
    assert result["masterRampCalls"] >= 1
    assert 0 in result["masterRampTargets"]


def test_service_unlock_while_muted_creates_no_context() -> None:
    result = run_service(
        {
            "calls": [
                {"method": "isMuted"},
                {"method": "unlock"},
                {"method": "playClueClick"},
                {"method": "playCompletion"},
            ]
        }
    )

    assert result["results"] == [True, False, False, False]
    assert result["contexts"] == 0
    assert result["resumes"] == 0
    assert result["createGain"] == 0
    assert result["createOscillator"] == 0
