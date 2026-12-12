(function () {
  "use strict";

  var EVENT_TYPES = {
    appOpen: "app_open",
    gameStart: "game_start",
    gameComplete: "game_complete",
    gameAbandon: "game_abandon"
  };

  var state = {
    flushing: false,
    activeGame: null
  };

  function store() {
    return window.CruciStorage || null;
  }

  function api() {
    return window.CruciApi || null;
  }

  function newId() {
    if (window.crypto && typeof window.crypto.randomUUID === "function") {
      return window.crypto.randomUUID();
    }
    return "evt-" + Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 10);
  }

  function nowIso() {
    return new Date().toISOString();
  }

  function isLoggedIn() {
    var client = api();
    return !!(client && typeof client.token === "function" && client.token());
  }

  function anonSessionId() {
    var storage = store();
    if (storage && typeof storage.getTelemetryAnonId === "function") {
      return storage.getTelemetryAnonId();
    }
    return "anon-session";
  }

  function cleanInt(value) {
    var n = Number(value);
    if (!isFinite(n) || n < 0) {
      return null;
    }
    return Math.floor(n);
  }

  function cleanPositiveInt(value) {
    var n = cleanInt(value);
    if (n === null || n <= 0) {
      return null;
    }
    return n;
  }

  function cleanText(value, maxLen) {
    if (value === null || value === undefined) {
      return null;
    }
    var text = String(value).replace(/\s+/g, " ").trim();
    if (!text) {
      return null;
    }
    return text.slice(0, maxLen || 64);
  }

  function basePayload(eventType, data) {
    var source = data || {};
    return {
      event_id: newId(),
      event_type: eventType,
      cefr_level: cleanText(source.cefr_level || source.level, 8),
      pack_id: cleanText(source.pack_id || source.packId, 64),
      classroom_id: cleanPositiveInt(source.classroom_id || source.classroomId),
      duration_seconds: cleanInt(source.duration_seconds),
      words_solved: cleanInt(source.words_solved),
      words_total: cleanInt(source.words_total),
      client_created_at: nowIso()
    };
  }

  function gameKey(data) {
    if (!data) {
      return "";
    }
    if (data.pack_id && data.block_id && data.mini_id) {
      return "pack:" + data.pack_id + ":" + data.block_id + ":" + data.mini_id;
    }
    if (data.puzzle_id !== undefined && data.puzzle_id !== null && data.puzzle_id !== "") {
      return "puzzle:" + String(data.puzzle_id);
    }
    return "game:" + String(data.level || "") + ":" + String(data.pack_id || "");
  }

  function enqueue(channel, payload) {
    var storage = store();
    if (!storage || typeof storage.enqueueTelemetry !== "function") {
      return payload;
    }
    return storage.enqueueTelemetry(channel, payload);
  }

  function sendOrQueue(channel, payload) {
    var client = api();
    var path = channel === "auth" ? "/api/telemetry/auth" : "/api/telemetry/anon";
    var body = Object.assign({}, payload);
    if (channel === "anon") {
      body.anon_session_id = anonSessionId();
    }
    if (!navigator.onLine || !client || typeof client.request !== "function") {
      enqueue(channel, body);
      return Promise.resolve({ queued: true });
    }
    if (channel === "auth" && !isLoggedIn()) {
      enqueue("auth", body);
      return Promise.resolve({ queued: true });
    }
    return client.request(path, {
      method: "POST",
      body: body,
      auth: channel === "auth"
    }).then(function () {
      return { ok: true };
    }).catch(function (error) {
      if (channel === "auth" && error && error.status === 401) {
        enqueue("auth", body);
        return { queued: true };
      }
      enqueue(channel, body);
      return { queued: true };
    });
  }

  function track(eventType, data) {
    var payload = basePayload(eventType, data);
    var channel = isLoggedIn() ? "auth" : "anon";
    return sendOrQueue(channel, payload);
  }

  function flushChannel(channel) {
    var storage = store();
    var client = api();
    if (!storage || typeof storage.getTelemetryQueue !== "function" || !client || typeof client.request !== "function") {
      return Promise.resolve(0);
    }
    if (!navigator.onLine) {
      return Promise.resolve(0);
    }
    if (channel === "auth" && !isLoggedIn()) {
      return Promise.resolve(0);
    }
    var queue = storage.getTelemetryQueue(channel);
    if (!queue.length) {
      return Promise.resolve(0);
    }
    var path = channel === "auth" ? "/api/telemetry/auth" : "/api/telemetry/anon";
    var sent = 0;

    function next(index) {
      if (index >= queue.length) {
        return Promise.resolve(sent);
      }
      var item = queue[index];
      var body = item && item.body ? item.body : null;
      if (!body || !body.event_id) {
        if (typeof storage.removeTelemetryQueued === "function") {
          storage.removeTelemetryQueued(channel, item && item.id);
        }
        return next(index + 1);
      }
      if (channel === "anon" && !body.anon_session_id) {
        body.anon_session_id = anonSessionId();
      }
      return client.request(path, { method: "POST", body: body, auth: channel === "auth" })
        .then(function () {
          if (typeof storage.removeTelemetryQueued === "function") {
            storage.removeTelemetryQueued(channel, item.id);
          }
          sent += 1;
          return next(index + 1);
        })
        .catch(function (error) {
          if (channel === "auth" && error && error.status === 401) {
            return Promise.resolve(sent);
          }
          return Promise.resolve(sent);
        });
    }
    return next(0);
  }

  function flushPending() {
    if (state.flushing) {
      return Promise.resolve(0);
    }
    state.flushing = true;
    return flushChannel("anon")
      .then(function (anonSent) {
        return flushChannel("auth").then(function (authSent) {
          state.flushing = false;
          return anonSent + authSent;
        });
      })
      .catch(function () {
        state.flushing = false;
        return 0;
      });
  }

  function normalizeGame(data) {
    var source = data || {};
    var game = {
      key: gameKey(source),
      level: cleanText(source.level || source.cefr_level, 8),
      pack_id: cleanText(source.pack_id || source.packId, 64),
      block_id: cleanText(source.block_id || source.blockId, 64),
      mini_id: cleanText(source.mini_id || source.miniId, 64),
      puzzle_id: source.puzzle_id || source.puzzleId || null,
      classroom_id: cleanPositiveInt(source.classroom_id || source.classroomId),
      words_total: cleanInt(source.words_total),
      words_solved: cleanInt(source.words_solved),
      startedAt: Date.now(),
      completed: false,
      abandoned: false
    };
    return game;
  }

  function currentDurationSeconds(game) {
    if (!game || !game.startedAt) {
      return 0;
    }
    return Math.max(0, Math.floor((Date.now() - Number(game.startedAt)) / 1000));
  }

  function snapshotGame(game, overrides) {
    var source = game || {};
    var extra = overrides || {};
    return {
      cefr_level: cleanText(extra.level || extra.cefr_level || source.level, 8),
      pack_id: cleanText(extra.pack_id || extra.packId || source.pack_id, 64),
      classroom_id: cleanPositiveInt(
        extra.classroom_id !== undefined ? extra.classroom_id : source.classroom_id
      ),
      duration_seconds: cleanInt(extra.duration_seconds !== undefined ? extra.duration_seconds : currentDurationSeconds(source)),
      words_solved: cleanInt(extra.words_solved !== undefined ? extra.words_solved : source.words_solved),
      words_total: cleanInt(extra.words_total !== undefined ? extra.words_total : source.words_total)
    };
  }

  function trackAppOpen() {
    return track(EVENT_TYPES.appOpen, {});
  }

  function trackGameStart(data) {
    var next = normalizeGame(data);
    if (!next.key) {
      return Promise.resolve(null);
    }
    if (state.activeGame && state.activeGame.key === next.key && !state.activeGame.completed && !state.activeGame.abandoned) {
      return Promise.resolve(null);
    }
    if (state.activeGame && !state.activeGame.completed && !state.activeGame.abandoned) {
      trackGameAbandon({ reason: "switch" });
    }
    state.activeGame = next;
    return track(EVENT_TYPES.gameStart, snapshotGame(next, { duration_seconds: 0, words_solved: 0 }));
  }

  function trackGameComplete(data) {
    var active = state.activeGame;
    var payload = snapshotGame(active, data || {});
    if (active) {
      active.completed = true;
      active.abandoned = false;
      if (payload.words_solved === null && payload.words_total !== null) {
        payload.words_solved = payload.words_total;
      }
    }
    return track(EVENT_TYPES.gameComplete, payload).then(function (result) {
      if (active && state.activeGame && state.activeGame.key === active.key) {
        state.activeGame = null;
      }
      return result;
    });
  }

  function trackGameAbandon(data) {
    var active = state.activeGame;
    if (!active || active.completed || active.abandoned) {
      return Promise.resolve(null);
    }
    active.abandoned = true;
    var payload = snapshotGame(active, data || {});
    return track(EVENT_TYPES.gameAbandon, payload).then(function (result) {
      if (state.activeGame && state.activeGame.key === active.key) {
        state.activeGame = null;
      }
      return result;
    });
  }

  function handleLifecycleAbandon() {
    if (!state.activeGame || state.activeGame.completed || state.activeGame.abandoned) {
      return;
    }
    var payload = basePayload(EVENT_TYPES.gameAbandon, snapshotGame(state.activeGame, {}));
    var channel = isLoggedIn() ? "auth" : "anon";
    var body = Object.assign({}, payload);
    if (channel === "anon") {
      body.anon_session_id = anonSessionId();
    }
    state.activeGame.abandoned = true;
    enqueue(channel, body);
    if (navigator.onLine && api() && typeof api().request === "function" && (channel === "anon" || isLoggedIn())) {
      var path = channel === "auth" ? "/api/telemetry/auth" : "/api/telemetry/anon";
      var promise = api().request(path, { method: "POST", body: body, auth: channel === "auth" });
      if (promise && typeof promise.then === "function") {
        promise.then(function () {
          var storage = store();
          if (storage && typeof storage.removeTelemetryQueued === "function") {
            storage.removeTelemetryQueued(channel, body.event_id);
          }
        }).catch(function () {
          return null;
        });
      }
    }
    state.activeGame = null;
  }

  window.addEventListener("online", function () {
    flushPending();
  });
  window.addEventListener("pagehide", handleLifecycleAbandon);
  document.addEventListener("visibilitychange", function () {
    if (document.visibilityState === "hidden") {
      handleLifecycleAbandon();
    }
  });

  window.CruciTelemetry = {
    trackAppOpen: trackAppOpen,
    trackGameStart: trackGameStart,
    trackGameComplete: trackGameComplete,
    trackGameAbandon: trackGameAbandon,
    flushPending: flushPending,
    _getActiveGame: function () {
      return state.activeGame ? Object.assign({}, state.activeGame) : null;
    }
  };
})();
