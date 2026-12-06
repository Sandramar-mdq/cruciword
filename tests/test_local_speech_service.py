from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

SERVICE = Path(__file__).resolve().parents[1] / "static" / "js" / "localSpeechService.js"

NODE_HARNESS = r"""
const service = require(process.argv[1]);
const payload = JSON.parse(process.argv[2]);
const network = [];
let utteranceCount = 0;
let getVoicesCount = 0;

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

function FakeUtterance(text) {
  utteranceCount += 1;
  this.text = text;
  this.lang = "";
  this.rate = null;
  this.voice = null;
  this.onstart = null;
  this.onend = null;
  this.onerror = null;
}

const spoken = [];
const cancellations = [];
const events = [];
const voiceListeners = [];
let currentVoices = payload.voices || [];
let lastUtterance = null;

const host = {
  window: {
    SpeechSynthesisUtterance: FakeUtterance,
    speechSynthesis: {
      getVoices: function () {
        getVoicesCount += 1;
        return currentVoices;
      },
      addEventListener: function (type, handler) {
        if (type === "voiceschanged") {
          voiceListeners.push(handler);
        }
      },
      removeEventListener: function (type, handler) {
        if (type !== "voiceschanged") {
          return;
        }
        const index = voiceListeners.indexOf(handler);
        if (index >= 0) {
          voiceListeners.splice(index, 1);
        }
      },
      speak: function (utterance) {
        spoken.push({
          text: utterance.text,
          lang: utterance.lang,
          rate: utterance.rate,
          voice: utterance.voice ? utterance.voice.name : null
        });
        lastUtterance = utterance;
      },
      cancel: function () {
        cancellations.push(true);
      }
    }
  }
};

if (payload.supported === false) {
  host.window.speechSynthesis = undefined;
  host.window.SpeechSynthesisUtterance = undefined;
}

const instance = service.create(host);
const results = (payload.calls || []).map(function (call) {
  if (call.method === "isSupported") {
    return instance.isSupported();
  }
  if (call.method === "getVoice") {
    const voice = instance.getVoice(call.lang);
    return voice ? voice.name : null;
  }
  if (call.method === "speak") {
    const options = {};
    Object.keys(call.options || {}).forEach(function (key) {
      options[key] = /^on[A-Z]/.test(key)
        ? function () {
            events.push(key);
          }
        : call.options[key];
    });
    return instance.speak(call.text, options);
  }
  if (call.method === "stop") {
    instance.stop();
    return true;
  }
  if (call.method === "end" && lastUtterance && lastUtterance.onend) {
    lastUtterance.onend();
    return true;
  }
  if (call.method === "error" && lastUtterance && lastUtterance.onerror) {
    lastUtterance.onerror();
    return true;
  }
  if (call.method === "voices") {
    currentVoices = call.voices || [];
    voiceListeners.slice().forEach(function (handler) {
      handler({ type: "voiceschanged" });
    });
    return true;
  }
  throw new Error("Operación desconocida: " + call.method);
});

console.log(
  JSON.stringify({
    results: results,
    spoken: spoken,
    cancellations: cancellations.length,
    events: events,
    network: network,
    utteranceCount: utteranceCount,
    getVoicesCount: getVoicesCount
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


def test_service_degrades_gracefully_without_browser_speech() -> None:
    result = run_service(
        {
            "supported": False,
            "calls": [
                {"method": "isSupported"},
                {"method": "speak", "text": "Hello"},
                {"method": "stop"},
            ],
        }
    )

    assert result["results"] == [False, False, True]
    assert result["spoken"] == []
    assert result["cancellations"] == 0
    assert result["network"] == []


def test_service_prefers_en_us_then_en_gb_voices() -> None:
    result = run_service(
        {
            "voices": [
                {"name": "British", "lang": "en-GB"},
                {"name": "American", "lang": "en-US"},
            ],
            "calls": [
                {"method": "getVoice"},
                {"method": "getVoice", "lang": "en-GB"},
            ],
        }
    )

    assert result["results"] == ["American", "British"]


def test_service_uses_only_en_gb_when_en_us_is_missing() -> None:
    result = run_service(
        {
            "voices": [{"name": "British", "lang": "en-GB"}],
            "calls": [{"method": "getVoice"}],
        }
    )

    assert result["results"] == ["British"]


def test_service_falls_back_to_any_english_voice() -> None:
    result = run_service(
        {
            "voices": [{"name": "Australian", "lang": "en-AU"}],
            "calls": [{"method": "getVoice"}],
        }
    )

    assert result["results"] == ["Australian"]


def test_service_falls_back_to_first_available_voice() -> None:
    result = run_service(
        {
            "voices": [{"name": "Spanish", "lang": "es-ES"}],
            "calls": [{"method": "getVoice"}],
        }
    )

    assert result["results"] == ["Spanish"]


def test_service_waits_for_async_voices_then_speaks_once() -> None:
    result = run_service(
        {
            "voices": [],
            "calls": [
                {"method": "speak", "text": "Hello"},
                {
                    "method": "voices",
                    "voices": [{"name": "American", "lang": "en-US"}],
                },
                {
                    "method": "voices",
                    "voices": [{"name": "British", "lang": "en-GB"}],
                },
            ],
        }
    )

    assert result["results"] == [True, True, True]
    assert len(result["spoken"]) == 1
    assert result["spoken"][0]["voice"] == "American"
    assert result["spoken"][0]["lang"] == "en-US"
    assert result["utteranceCount"] == 1
    assert result["network"] == []


def test_service_stop_cancels_pending_async_voices() -> None:
    result = run_service(
        {
            "voices": [],
            "calls": [
                {"method": "speak", "text": "Hello"},
                {"method": "stop"},
                {
                    "method": "voices",
                    "voices": [{"name": "American", "lang": "en-US"}],
                },
            ],
        }
    )

    assert result["results"] == [True, True, True]
    assert result["spoken"] == []
    assert result["cancellations"] == 2
    assert result["utteranceCount"] == 0


def test_service_uses_normal_and_slow_rates() -> None:
    result = run_service(
        {
            "voices": [{"name": "American", "lang": "en-US"}],
            "calls": [
                {"method": "speak", "text": "A round fruit.", "options": {"rate": "normal"}},
                {"method": "speak", "text": "A round fruit.", "options": {"rate": "slow"}},
            ],
        }
    )

    assert result["results"] == [True, True]
    assert [item["rate"] for item in result["spoken"]] == [0.85, 0.65]
    assert [item["lang"] for item in result["spoken"]] == ["en-US", "en-US"]
    assert [item["voice"] for item in result["spoken"]] == ["American", "American"]


def test_service_stops_speech_and_reports_completion_callbacks() -> None:
    result = run_service(
        {
            "voices": [{"name": "American", "lang": "en-US"}],
            "calls": [
                {
                    "method": "speak",
                    "text": "Hello",
                    "options": {"onEnd": True, "onError": True},
                },
                {"method": "stop"},
                {"method": "end"},
                {"method": "error"},
            ],
        }
    )

    assert result["results"] == [True, True, True, True]
    assert result["cancellations"] == 2
    assert result["events"] == ["onEnd", "onError"]


def test_service_never_uses_external_network_apis() -> None:
    result = run_service(
        {
            "voices": [{"name": "American", "lang": "en-US"}],
            "calls": [
                {"method": "getVoice"},
                {"method": "speak", "text": "Hello"},
                {"method": "stop"},
            ],
        }
    )

    assert result["network"] == []
    source = SERVICE.read_text(encoding="utf-8")
    for forbidden in (
        "fetch(",
        "XMLHttpRequest",
        "WebSocket",
        "EventSource",
        "sendBeacon",
        "axios",
        "https://",
        "http://",
    ):
        assert forbidden not in source


def test_service_create_alone_touches_no_speech_api() -> None:
    result = run_service({"voices": [{"name": "American", "lang": "en-US"}], "calls": []})

    assert result["results"] == []
    assert result["spoken"] == []
    assert result["cancellations"] == 0
    assert result["utteranceCount"] == 0
    assert result["getVoicesCount"] == 0
    assert result["network"] == []


def test_service_speak_cancels_before_speaking_once() -> None:
    result = run_service(
        {
            "voices": [{"name": "American", "lang": "en-US"}],
            "calls": [{"method": "speak", "text": "Hello"}],
        }
    )

    assert result["results"] == [True]
    assert result["cancellations"] == 1
    assert len(result["spoken"]) == 1
    assert result["utteranceCount"] == 1


def test_service_stop_cancels_without_speaking() -> None:
    result = run_service(
        {
            "voices": [{"name": "American", "lang": "en-US"}],
            "calls": [{"method": "stop"}],
        }
    )

    assert result["results"] == [True]
    assert result["cancellations"] == 1
    assert result["spoken"] == []
    assert result["utteranceCount"] == 0


def test_service_empty_text_does_not_speak() -> None:
    result = run_service(
        {
            "voices": [{"name": "American", "lang": "en-US"}],
            "calls": [
                {"method": "speak", "text": ""},
                {"method": "speak", "text": "   "},
                {"method": "speak", "text": None},
            ],
        }
    )

    assert result["results"] == [False, False, False]
    assert result["spoken"] == []
    assert result["cancellations"] == 0
    assert result["utteranceCount"] == 0
