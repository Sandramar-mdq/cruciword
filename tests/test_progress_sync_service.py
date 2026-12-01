from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

SERVICE = Path(__file__).resolve().parents[1] / "static" / "js" / "progressSyncService.js"

NODE_HARNESS = r"""
const service = require(process.argv[1]);
const payload = JSON.parse(process.argv[2]);
const storageValues = {};
const queue = [];
const requests = [];
const network = [];

function blocked(name) {
  return function () {
    network.push(name);
    throw new Error("Acceso a red bloqueado");
  };
}

globalThis.fetch = blocked("fetch");
globalThis.XMLHttpRequest = function () { network.push("XMLHttpRequest"); };
globalThis.WebSocket = function () { network.push("WebSocket"); };
globalThis.EventSource = function () { network.push("EventSource"); };
globalThis.sendBeacon = blocked("sendBeacon");

globalThis.localStorage = {
  getItem: function (key) {
    return Object.prototype.hasOwnProperty.call(storageValues, key) ? storageValues[key] : null;
  },
  setItem: function (key, value) { storageValues[key] = value; }
};

globalThis.CruciStorage = {
  enqueue: function (item) {
    const queued = Object.assign({ id: "q" + (queue.length + 1) }, item);
    queue.push(queued);
    return queued;
  },
  getQueue: function () { return queue.slice(); },
  removeQueued: function (id) {
    const index = queue.findIndex(function (item) { return item.id === id; });
    if (index >= 0) { queue.splice(index, 1); }
    return true;
  },
  getSession: function () { return payload.sessionToken || null; }
};

globalThis.navigator = { onLine: payload.onLine };

function makeRequest(shouldSucceed, errorMessage) {
  return function (url, config) {
    requests.push({ url: url, config: config });
    if (!shouldSucceed) {
      return Promise.reject(new Error(errorMessage || "Servidor no disponible"));
    }
    return Promise.resolve({ status: 200, data: { completed: true, message: "Listo" } });
  };
}

const settings = {
  token: payload.token === null && payload.sessionToken ? undefined : payload.token,
  onLine: payload.onLine,
  request: makeRequest(!payload.requestError, payload.requestError ? "Servidor no disponible" : null)
};

(async function () {
  const first = service.recordCompletion(payload.first);
  const repeated = payload.repeat
    ? service.recordCompletion(payload.repeatFirst || payload.first)
    : first;
  const syncResult = await service.syncCompletion(payload.first, settings);
  const afterFirst = {
    queue: queue.slice(),
    entry: service.getEntry(payload.first.puzzleId)
  };
  let secondSync = null;

  if (payload.retryOnline) {
    settings.onLine = true;
    settings.token = payload.retryToken || "retry-token";
    settings.request = makeRequest(
      !payload.retryError,
      payload.retryError ? "Servidor no disponible" : null
    );
    secondSync = await service.syncPending(settings);
  } else if (payload.repeatSync) {
    secondSync = await service.syncPending(settings);
  }

  console.log(JSON.stringify({
    first: first,
    repeated: repeated,
    syncResult: syncResult,
    afterFirst: afterFirst,
    secondSync: secondSync,
    all: service.getAll(),
    queue: queue,
    requests: requests,
    storageKeys: Object.keys(storageValues),
    network: network
  }));
})().catch(function (error) {
  console.error(error);
  process.exitCode = 1;
});
"""


def run_sync(payload: dict[str, Any]) -> dict[str, Any]:
    process = subprocess.run(
        ["node", "-e", NODE_HARNESS, str(SERVICE), json.dumps(payload)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert process.returncode == 0, process.stderr
    return json.loads(process.stdout)


COMPLETION = {
    "puzzleId": "7",
    "eventId": "event-1",
    "achievementScore": 280,
    "achievement": {
        "totalPoints": 280,
        "correctWords": 2,
        "totalWords": 2,
        "words": [
            {
                "clueKey": "1_across",
                "word": "APPLE",
                "hintsUsed": 2,
                "points": 90,
            },
            {
                "clueKey": "2_down",
                "word": "HOUSE",
                "hintsUsed": 2,
                "points": 90,
            },
        ],
    },
    "learnedWords": [
        {
            "clueKey": "1_across",
            "word": "APPLE",
            "hintsUsed": 2,
            "points": 90,
        },
        {
            "clueKey": "2_down",
            "word": "HOUSE",
            "hintsUsed": 2,
            "points": 90,
        },
    ],
    "hintMetrics": {
        "totalHints": 4,
        "byWord": {"1_across": 2, "2_down": 2},
    },
    "answers": {"1_across": "APPLE", "2_down": "HOUSE"},
    "hintsByWord": {"1_across": 2, "2_down": 2},
    "backendPayload": {
        "answers": {"1_across": "APPLE", "2_down": "HOUSE"},
        "power_mode_used": False,
        "hints_used": 4,
    },
}


def test_offline_record_is_explicitly_unsynced_and_keeps_all_metrics() -> None:
    result = run_sync(
        {
            "first": COMPLETION,
            "onLine": False,
            "token": None,
            "repeat": True,
            "repeatSync": True,
        }
    )

    entry = result["all"]["puzzles"]["7"]
    assert result["storageKeys"] == ["cruciword_progress_v1"]
    assert result["all"]["schemaVersion"] == 1
    assert entry["puzzleId"] == "7"
    assert entry["eventId"] == "event-1"
    assert entry["updatedAt"] and entry["completedAt"]
    assert entry["synced"] is False
    assert entry["syncState"] == "pending"
    assert entry["syncedAt"] is None
    assert entry["achievementScore"] == 280
    assert [item["word"] for item in entry["learnedWords"]] == ["APPLE", "HOUSE"]
    assert entry["hintMetrics"] == {
        "totalHints": 4,
        "byWord": {"1_across": 2, "2_down": 2},
    }
    assert result["repeated"]["eventId"] == "event-1"
    assert len(result["queue"]) == 1
    assert result["queue"][0]["url"] == "/api/puzzles/7/progress"
    assert result["queue"][0]["body"]["hints_used"] == 4
    assert entry["queueItemId"] == "q1"
    assert result["secondSync"]["queued"] == ["7"]
    assert len(result["queue"]) == 1
    assert result["requests"] == []
    assert result["network"] == []


def test_online_success_marks_synced_true_without_queue_duplicates() -> None:
    result = run_sync(
        {"first": COMPLETION, "onLine": True, "token": "token-local"}
    )

    assert result["syncResult"]["summary"]["synced"] == ["7"]
    assert result["requests"][0]["url"] == "/api/puzzles/7/progress"
    assert result["requests"][0]["config"]["body"]["hints_used"] == 4
    entry = result["all"]["puzzles"]["7"]
    assert entry["synced"] is True
    assert entry["syncState"] == "synced"
    assert entry["syncedAt"]
    assert entry["lastError"] is None
    assert result["syncResult"]["data"]["message"] == "Listo"
    assert result["queue"] == []
    assert result["network"] == []


def test_failed_request_keeps_local_record_pending_and_queued_once() -> None:
    result = run_sync(
        {
            "first": COMPLETION,
            "onLine": True,
            "token": "token-local",
            "requestError": True,
            "repeatSync": True,
        }
    )

    entry = result["all"]["puzzles"]["7"]
    assert entry["synced"] is False
    assert entry["syncState"] == "pending"
    assert entry["lastError"] == "Servidor no disponible"
    assert len(result["queue"]) == 1
    assert entry["queueItemId"] == "q1"
    assert result["syncResult"]["summary"]["failed"] == ["7"]
    assert result["secondSync"]["failed"] == ["7"]
    assert len(result["queue"]) == 1
    assert result["network"] == []


def test_retry_after_offline_syncs_and_removes_queue_item() -> None:
    result = run_sync(
        {
            "first": COMPLETION,
            "onLine": False,
            "token": None,
            "retryOnline": True,
        }
    )

    assert result["syncResult"]["summary"]["queued"] == ["7"]
    assert len(result["afterFirst"]["queue"]) == 1
    assert result["secondSync"]["synced"] == ["7"]
    entry = result["all"]["puzzles"]["7"]
    assert entry["synced"] is True
    assert entry["syncState"] == "synced"
    assert entry["queueItemId"] is None
    assert result["queue"] == []
    assert len(result["requests"]) == 1
    assert result["network"] == []


def test_new_event_cannot_duplicate_a_pending_puzzle() -> None:
    newer = dict(COMPLETION)
    newer["eventId"] = "event-2"
    newer["achievementScore"] = 300
    result = run_sync(
        {
            "first": COMPLETION,
            "onLine": False,
            "token": None,
            "repeat": True,
            "repeatFirst": newer,
        }
    )

    entry = result["all"]["puzzles"]["7"]
    assert entry["eventId"] == "event-1"
    assert entry["achievementScore"] == 280
    assert len(result["queue"]) == 1
    assert result["network"] == []


def test_session_token_is_used_when_no_explicit_token_is_given() -> None:
    result = run_sync(
        {
            "first": COMPLETION,
            "onLine": True,
            "token": None,
            "sessionToken": "session-token",
        }
    )

    assert result["syncResult"]["summary"]["synced"] == ["7"]
    assert result["all"]["puzzles"]["7"]["synced"] is True
    assert result["network"] == []
