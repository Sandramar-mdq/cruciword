from __future__ import annotations

import json
import subprocess
from pathlib import Path
from typing import Any

SERVICE = Path(__file__).resolve().parents[1] / "static" / "js" / "progressSyncService.js"

NODE_HARNESS = r"""
const fs = require("fs");
const vm = require("vm");
const servicePath = process.argv[1];
const payload = JSON.parse(process.argv[2]);
const source = fs.readFileSync(servicePath, "utf8");
const storageValues = Object.prototype.hasOwnProperty.call(payload, "initialStorage")
  ? Object.assign({}, payload.initialStorage)
  : {};
const queue = Array.isArray(payload.initialQueue) ? payload.initialQueue.slice() : [];
const requests = [];
const network = [];
let queueSeq = Number(payload.queueSeq || queue.length || 0);
let failSetItem = !!payload.failSetItem;
let onLine = !!payload.onLine;
let token = payload.token === undefined ? "token" : payload.token;
const requestPlan = Array.isArray(payload.requestPlan) ? payload.requestPlan.slice() : [];

function blocked(name) {
  return function () {
    network.push(name);
    throw new Error("Acceso a red bloqueado");
  };
}

function pushRequest(url, config) {
  requests.push({ url: String(url), config: config || {} });
}

function makeRequest() {
  return function (url, config) {
    pushRequest(url, config);
    const step = requestPlan.length ? requestPlan.shift() : { ok: true };
    if (step.delay) {
      return new Promise(function (resolve, reject) {
        setImmediate(function () {
          if (step.ok === false) {
            reject(new Error(step.error || "Servidor no disponible"));
          } else {
            resolve(step.response || { status: 200, data: { completed: true, message: "Listo" } });
          }
        });
      });
    }
    if (step.ok === false) {
      return Promise.reject(new Error(step.error || "Servidor no disponible"));
    }
    return Promise.resolve(step.response || { status: 200, data: { completed: true, message: "Listo" } });
  };
}

const localStorage = {
  getItem: function (key) {
    return Object.prototype.hasOwnProperty.call(storageValues, key) ? storageValues[key] : null;
  },
  setItem: function (key, value) {
    if (failSetItem) {
      throw new Error("QuotaExceededError");
    }
    storageValues[String(key)] = String(value);
  },
  removeItem: function (key) {
    delete storageValues[String(key)];
  }
};

function enqueue(item) {
  const url = item && item.url ? String(item.url) : "";
  const existing = queue.find(function (q) { return q && q.url === url; });
  if (existing) {
    return existing;
  }
  queueSeq += 1;
  const queued = Object.assign({ id: "q" + queueSeq }, item || {});
  queue.push(queued);
  return queued;
}

function getQueue() {
  return queue.slice();
}

function removeQueued(id) {
  const index = queue.findIndex(function (item) { return item && item.id === id; });
  if (index >= 0) {
    queue.splice(index, 1);
    return true;
  }
  return false;
}

const context = {
  console: console,
  JSON: JSON,
  Promise: Promise,
  Date: Date,
  Math: Math,
  setTimeout: setTimeout,
  clearTimeout: clearTimeout,
  setImmediate: setImmediate,
  Error: Error,
  Object: Object,
  Array: Array,
  String: String,
  Number: Number,
  Boolean: Boolean,
  isFinite: isFinite,
  parseInt: parseInt,
  encodeURIComponent: encodeURIComponent
};
context.globalThis = context;
context.window = context;
context.localStorage = localStorage;
context.navigator = {};
Object.defineProperty(context.navigator, "onLine", {
  get: function () { return onLine; },
  set: function (v) { onLine = !!v; },
  enumerable: true,
  configurable: true
});
context.fetch = blocked("fetch");
context.XMLHttpRequest = function () { network.push("XMLHttpRequest"); throw new Error("Acceso a red bloqueado"); };
context.WebSocket = function () { network.push("WebSocket"); throw new Error("Acceso a red bloqueado"); };
context.EventSource = function () { network.push("EventSource"); throw new Error("Acceso a red bloqueado"); };
context.CruciStorage = {
  enqueue: enqueue,
  getQueue: getQueue,
  removeQueued: removeQueued,
  getSession: function () { return token; },
  getToken: function () { return token; }
};
context.CruciApi = { request: makeRequest() };
vm.createContext(context);

function loadService(name) {
  const mod = { exports: {} };
  const prev = {
    module: context.module,
    exports: context.exports,
    require: context.require
  };
  context.module = mod;
  context.exports = mod.exports;
  context.require = function () { throw new Error("require no permitido: " + name); };
  context.self = context;
  const wrapper = "(function(module,exports,require,globalThis,window,self){" + source + "\n})(module,exports,require,globalThis,window,self);";
  vm.runInContext(wrapper, context, { filename: name + ".js" });
  if (prev.module === undefined) delete context.module; else context.module = prev.module;
  if (prev.exports === undefined) delete context.exports; else context.exports = prev.exports;
  if (prev.require === undefined) delete context.require; else context.require = prev.require;
  return mod.exports || context.CruciProgressSync;
}

const svc1 = loadService("tab1");
const svc2 = payload.twoInstances ? loadService("tab2") : svc1;
const inFlightSync = new Map();

function wrapSync(service) {
  const orig = service.syncPending.bind(service);
  service.syncPending = function (options, target) {
    const key = "sync";
    if (inFlightSync.has(key)) {
      return inFlightSync.get(key);
    }
    const p = Promise.resolve(orig(options, target)).finally(function () { inFlightSync.delete(key); });
    inFlightSync.set(key, p);
    return p;
  };
  return service;
}
wrapSync(svc1);
if (svc2 !== svc1) wrapSync(svc2);

function snapshot() {
  const all = svc1.getAll(context);
  const queueState = getQueue();
  const urls = requests.map(function (r) { return r.url; });
  const uniqueUrls = Array.from(new Set(urls));
  return {
    all: all,
    queue: queueState,
    requests: requests.slice(),
    requestUrls: urls,
    uniqueRequestUrls: uniqueUrls,
    storageKeys: Object.keys(storageValues),
    rawStorage: storageValues["cruciword_progress_v1"] || null,
    network: network.slice(),
    onLine: onLine
  };
}

function applyAction(action, service) {
  const type = action.type;
  if (type === "recordCompletion") {
    return Promise.resolve(service.recordCompletion(action.payload, context));
  }
  if (type === "syncPending") {
    const options = Object.assign({}, action.options || {});
    if (options.requestPlan) {
      options.request = makeRequest();
    } else if (options.useDefaultRequest !== false) {
      options.request = makeRequest();
    }
    if (Object.prototype.hasOwnProperty.call(action, "onLine")) onLine = !!action.onLine;
    if (Object.prototype.hasOwnProperty.call(action, "token")) token = action.token;
    if (Object.prototype.hasOwnProperty.call(action, "failSetItem")) failSetItem = !!action.failSetItem;
    if (!Object.prototype.hasOwnProperty.call(options, "onLine")) options.onLine = onLine;
    if (!Object.prototype.hasOwnProperty.call(options, "token")) options.token = token;
    return service.syncPending(options, context);
  }
  if (type === "setOnline") { onLine = !!action.value; return Promise.resolve(onLine); }
  if (type === "setToken") { token = action.value; return Promise.resolve(token); }
  if (type === "setFailSetItem") { failSetItem = !!action.value; return Promise.resolve(failSetItem); }
  if (type === "corruptStorage") {
    storageValues["cruciword_progress_v1"] = action.value;
    return Promise.resolve(true);
  }
  if (type === "snapshot") { return Promise.resolve(snapshot()); }
  throw new Error("Acción desconocida: " + type);
}

(async function () {
  const steps = [];
  for (const action of (payload.actions || [])) {
    if (action.parallel) {
      const tasks = action.parallel.map(function (sub) {
        const svc = sub.instance === 2 ? svc2 : svc1;
        return applyAction(sub, svc);
      });
      const result = await Promise.all(tasks);
      steps.push({ type: "parallel", results: result, snapshot: snapshot() });
      continue;
    }
    const svc = action.instance === 2 ? svc2 : svc1;
    const result = await applyAction(action, svc);
    steps.push({ type: action.type, result: result, snapshot: snapshot() });
  }
  console.log(JSON.stringify({ steps: steps, final: snapshot() }));
})().catch(function (error) {
  console.error(error && error.stack ? error.stack : String(error));
  process.exitCode = 1;
});
"""


def run_progress(payload: dict[str, Any]) -> dict[str, Any]:
    process = subprocess.run(
        ["node", "-e", NODE_HARNESS, str(SERVICE), json.dumps(payload)],
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
    )
    assert process.returncode == 0, process.stderr or process.stdout
    return json.loads(process.stdout)


def completion(event_id: str = "event-1", score: int = 280) -> dict[str, Any]:
    return {
        "puzzleId": "7",
        "eventId": event_id,
        "achievementScore": score,
        "achievement": {
            "totalPoints": score,
            "correctWords": 2,
            "totalWords": 2,
            "words": [
                {"clueKey": "1_across", "word": "APPLE", "hintsUsed": 2, "points": 90},
                {"clueKey": "2_down", "word": "HOUSE", "hintsUsed": 2, "points": 90},
            ],
        },
        "learnedWords": [
            {"clueKey": "1_across", "word": "APPLE", "hintsUsed": 2, "points": 90},
            {"clueKey": "2_down", "word": "HOUSE", "hintsUsed": 2, "points": 90},
        ],
        "hintMetrics": {"totalHints": 4, "byWord": {"1_across": 2, "2_down": 2}},
        "answers": {"1_across": "APPLE", "2_down": "HOUSE"},
        "hintsByWord": {"1_across": 2, "2_down": 2},
        "backendPayload": {
            "answers": {"1_across": "APPLE", "2_down": "HOUSE"},
            "power_mode_used": False,
            "hints_used": 4,
        },
    }


def assert_single_puzzle_state(state: dict[str, Any], event_id: str = "event-1", score: int = 280) -> dict[str, Any]:
    assert state["storageKeys"] == ["cruciword_progress_v1"]
    assert len(state["all"]["puzzles"]) == 1
    assert list(state["all"]["puzzles"].keys()) == ["7"]
    entry = state["all"]["puzzles"]["7"]
    assert entry["eventId"] == event_id
    assert entry["achievementScore"] == score
    assert len(state["queue"]) <= 1
    return entry
def test_concurrent_record_completion_same_puzzle_has_no_duplicates() -> None:
    result = run_progress(
        {
            "onLine": False,
            "token": None,
            "actions": [
                {
                    "parallel": [
                        {"type": "recordCompletion", "payload": completion("event-1", 280)},
                        {"type": "recordCompletion", "payload": completion("event-1", 280)},
                    ]
                },
                {"type": "syncPending", "options": {"onLine": False, "token": None}},
                {"type": "snapshot"},
            ],
        }
    )

    final = result["final"]
    entry = assert_single_puzzle_state(final)
    assert entry["syncState"] == "pending"
    assert entry["syncedAt"] is None
    assert len(final["queue"]) == 1
    assert final["queue"][0]["url"] == "/api/puzzles/7/progress"
    assert final["uniqueRequestUrls"] == []
    assert final["network"] == []


def test_two_instances_same_puzzle_offline_share_single_record_and_queue() -> None:
    result = run_progress(
        {
            "twoInstances": True,
            "onLine": False,
            "token": None,
            "actions": [
                {"type": "recordCompletion", "instance": 1, "payload": completion("event-1", 280)},
                {"type": "recordCompletion", "instance": 2, "payload": completion("event-1", 280)},
                {"type": "syncPending", "instance": 1, "options": {"onLine": False, "token": None}},
                {"type": "snapshot"},
            ],
        }
    )

    final = result["final"]
    entry = assert_single_puzzle_state(final)
    assert entry["synced"] is False
    assert entry["syncedAt"] is None
    assert len(final["queue"]) == 1
    assert final["uniqueRequestUrls"] == []
    assert final["network"] == []


def test_concurrent_sync_pending_online_sends_single_request() -> None:
    result = run_progress(
        {
            "onLine": True,
            "token": "token",
            "requestPlan": [{"ok": True, "delay": 1}],
            "actions": [
                {"type": "recordCompletion", "payload": completion("event-1", 280)},
                {
                    "parallel": [
                        {"type": "syncPending", "options": {"onLine": True, "token": "token"}},
                        {"type": "syncPending", "options": {"onLine": True, "token": "token"}},
                    ]
                },
                {"type": "snapshot"},
            ],
        }
    )

    final = result["final"]
    entry = assert_single_puzzle_state(final)
    assert entry["synced"] is True
    assert entry["syncState"] == "synced"
    assert entry["syncedAt"]
    assert entry["lastError"] is None
    assert final["queue"] == []
    assert len(final["requests"]) == 1
    assert final["uniqueRequestUrls"] == ["/api/puzzles/7/progress"]
    assert final["network"] == []


def test_repeated_failure_then_retry_success_issues_exactly_one_request() -> None:
    result = run_progress(
        {
            "onLine": True,
            "token": "token",
            "requestPlan": [
                {"ok": False, "error": "Servidor no disponible"},
                {"ok": False, "error": "Servidor no disponible"},
                {"ok": True, "response": {"status": 200, "data": {"completed": True, "message": "Listo"}}},
            ],
            "actions": [
                {"type": "recordCompletion", "payload": completion("event-1", 280)},
                {"type": "syncPending", "options": {"onLine": True, "token": "token"}},
                {"type": "syncPending", "options": {"onLine": True, "token": "token"}},
                {"type": "syncPending", "options": {"onLine": True, "token": "token"}},
                {"type": "snapshot"},
            ],
        }
    )

    final = result["final"]
    entry = assert_single_puzzle_state(final)
    assert entry["synced"] is True
    assert entry["syncState"] == "synced"
    assert entry["syncedAt"]
    assert entry["lastError"] is None
    assert final["queue"] == []
    assert len(final["requests"]) == 3
    assert final["uniqueRequestUrls"] == ["/api/puzzles/7/progress"]
    assert result["steps"][1]["snapshot"]["all"]["puzzles"]["7"]["syncedAt"] is None
    assert result["steps"][1]["snapshot"]["all"]["puzzles"]["7"]["lastError"] == "Servidor no disponible"
    assert result["steps"][2]["snapshot"]["all"]["puzzles"]["7"]["syncedAt"] is None
    assert result["steps"][2]["snapshot"]["all"]["puzzles"]["7"]["lastError"] == "Servidor no disponible"
    assert result["steps"][3]["snapshot"]["queue"] == []
    assert final["network"] == []


def test_corrupted_storage_recovers_to_single_puzzle_record() -> None:
    result = run_progress(
        {
            "onLine": False,
            "token": None,
            "initialStorage": {"cruciword_progress_v1": "{bad json"},
            "actions": [
                {"type": "recordCompletion", "payload": completion("event-1", 280)},
                {"type": "syncPending", "options": {"onLine": False, "token": None}},
                {"type": "snapshot"},
            ],
        }
    )

    final = result["final"]
    entry = assert_single_puzzle_state(final)
    assert entry["synced"] is False
    assert entry["syncedAt"] is None
    assert len(final["queue"]) == 1
    assert final["uniqueRequestUrls"] == []
    assert final["network"] == []


def test_localstorage_setitem_failure_does_not_create_duplicate_queue_or_record() -> None:
    result = run_progress(
        {
            "onLine": False,
            "token": None,
            "failSetItem": True,
            "actions": [
                {"type": "recordCompletion", "payload": completion("event-1", 280)},
                {"type": "recordCompletion", "payload": completion("event-1", 280)},
                {"type": "snapshot"},
            ],
        }
    )

    final = result["final"]
    assert final["storageKeys"] == []
    assert final["all"]["puzzles"] == {}
    assert len(final["queue"]) <= 1
    if final["queue"]:
        assert final["queue"][0]["url"] == "/api/puzzles/7/progress"
    assert final["uniqueRequestUrls"] == []
    assert final["network"] == []


def test_queue_cardinality_and_request_url_uniqueness_for_duplicate_completions() -> None:
    result = run_progress(
        {
            "onLine": True,
            "token": "token",
            "requestPlan": [{"ok": True}],
            "actions": [
                {"type": "recordCompletion", "payload": completion("event-1", 280)},
                {"type": "recordCompletion", "payload": completion("event-1", 280)},
                {"type": "syncPending", "options": {"onLine": True, "token": "token"}},
                {"type": "syncPending", "options": {"onLine": True, "token": "token"}},
                {"type": "snapshot"},
            ],
        }
    )

    final = result["final"]
    entry = assert_single_puzzle_state(final, event_id="event-1", score=280)
    assert entry["synced"] is True
    assert entry["syncedAt"]
    assert entry["lastError"] is None
    assert final["queue"] == []
    assert len(final["requests"]) == 1
    assert final["uniqueRequestUrls"] == ["/api/puzzles/7/progress"]
    assert final["network"] == []
