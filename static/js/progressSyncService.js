(function (root, factory) {
  "use strict";

  var api = factory(root);
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  if (root) {
    root.CruciProgressSync = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (root) {
  "use strict";

  var KEY = "cruciword_progress_v1";
  var SCHEMA_VERSION = 1;

  function objectOrEmpty(value) {
    return value && typeof value === "object" && !Array.isArray(value) ? value : {};
  }

  function storage(target) {
    var current = target || root || {};
    return current.localStorage || null;
  }

  function now() {
    return new Date().toISOString();
  }

  function newId(target) {
    var current = target || root || {};
    if (current.crypto && typeof current.crypto.randomUUID === "function") {
      return current.crypto.randomUUID();
    }
    return "cw-" + Date.now().toString(36) + "-" + Math.random().toString(36).slice(2);
  }

  function readAll(target) {
    var store = storage(target);
    if (!store || typeof store.getItem !== "function") {
      return { schemaVersion: SCHEMA_VERSION, puzzles: {} };
    }
    var parsed = {};
    try {
      parsed = JSON.parse(store.getItem(KEY) || "{}");
    } catch (error) {
      parsed = {};
    }
    var data = objectOrEmpty(parsed);
    return {
      schemaVersion: SCHEMA_VERSION,
      updatedAt: data.updatedAt || null,
      puzzles: objectOrEmpty(data.puzzles)
    };
  }

  function writeAll(target, all) {
    var store = storage(target);
    if (!store || typeof store.setItem !== "function") {
      return null;
    }
    var payload = {
      schemaVersion: SCHEMA_VERSION,
      puzzles: objectOrEmpty(all.puzzles),
      updatedAt: now()
    };
    try {
      store.setItem(KEY, JSON.stringify(payload));
      return payload;
    } catch (error) {
      return null;
    }
  }

  function getEntry(puzzleId, target) {
    return objectOrEmpty(readAll(target).puzzles[String(puzzleId)]);
  }

  function isSynced(entry) {
    return !!(entry && (entry.synced === true || entry.syncState === "synced"));
  }

  function getQueue(target, settings) {
    if (settings && Array.isArray(settings.queue)) {
      return settings.queue;
    }
    var current = target || root || {};
    if (current.CruciStorage && typeof current.CruciStorage.getQueue === "function") {
      return current.CruciStorage.getQueue();
    }
    return [];
  }

  function removeQueued(id, target, settings) {
    if (!id) {
      return false;
    }
    if (settings && typeof settings.removeQueued === "function") {
      settings.removeQueued(id);
      return true;
    }
    var current = target || root || {};
    if (current.CruciStorage && typeof current.CruciStorage.removeQueued === "function") {
      current.CruciStorage.removeQueued(id);
      return true;
    }
    return false;
  }

  function enqueueEntry(entry, target, settings) {
    if (!entry || !entry.puzzleId) {
      return null;
    }
    var current = target || root || {};
    var queue = getQueue(target, settings);
    var url = "/api/puzzles/" + entry.puzzleId + "/progress";
    var existing = queue.filter(function (item) {
      return item && (item.id === entry.queueItemId || item.url === url);
    })[0];
    if (existing) {
      return existing;
    }
    var queuer = settings && settings.enqueue;
    if (!queuer && current.CruciStorage && typeof current.CruciStorage.enqueue === "function") {
      queuer = function (payload) {
        return current.CruciStorage.enqueue(payload);
      };
    }
    if (!queuer) {
      return null;
    }
    try {
      return queuer({
        url: url,
        method: "POST",
        body: objectOrEmpty(entry.backendPayload)
      });
    } catch (error) {
      return null;
    }
  }

  function normalizeWords(value) {
    return (Array.isArray(value) ? value : [])
      .map(function (item) {
        if (typeof item === "string") {
          return { clueKey: "", word: item.trim().toUpperCase(), hintsUsed: 0, points: 0 };
        }
        var data = objectOrEmpty(item);
        return {
          clueKey: String(data.clueKey || ""),
          word: String(data.word || "").trim().toUpperCase(),
          hintsUsed: Number(data.hintsUsed) || 0,
          points: Number(data.points) || 0
        };
      })
      .filter(function (item) {
        return item.word.length > 0;
      });
  }

  function normalizeHints(hintsByWord, hintMetrics, learnedWords) {
    var byWord = objectOrEmpty(hintMetrics && hintMetrics.byWord ? hintMetrics.byWord : hintsByWord);
    var total = Number(hintMetrics && hintMetrics.totalHints);
    if (!isFinite(total)) {
      total = Object.keys(byWord).reduce(function (sum, clueKey) {
        return sum + (Number(byWord[clueKey]) || 0);
      }, 0);
    }
    return { totalHints: Math.max(0, Math.floor(total)), byWord: byWord };
  }

  function recordCompletion(payload, target) {
    var data = objectOrEmpty(payload);
    var puzzleId = String(data.puzzleId || "");
    if (!puzzleId) {
      return null;
    }
    var all = readAll(target);
    var existing = objectOrEmpty(all.puzzles[puzzleId]);
    if (existing.puzzleId && !isSynced(existing)) {
      return existing;
    }
    if (data.eventId && existing.eventId === data.eventId) {
      return existing;
    }
    if (existing.queueItemId) {
      removeQueued(existing.queueItemId, target, null);
    }
    var timestamp = now();
    var achievement = objectOrEmpty(data.achievement);
    var answers = objectOrEmpty(data.answers);
    var hintsByWord = objectOrEmpty(data.hintsByWord);
    var learnedWords = Array.isArray(data.learnedWords)
      ? normalizeWords(data.learnedWords)
      : normalizeWords(achievement.words);
    var hintMetrics = normalizeHints(hintsByWord, data.hintMetrics, learnedWords);
    var score = Number(data.achievementScore);
    if (!isFinite(score)) {
      score = Number(achievement.totalPoints);
    }
    var backendPayload = Object.keys(objectOrEmpty(data.backendPayload)).length
      ? objectOrEmpty(data.backendPayload)
      : {
          answers: answers,
          power_mode_used: false,
          hints_used: hintMetrics.totalHints
        };
    var entry = {
      puzzleId: puzzleId,
      eventId: String(data.eventId || newId(target)),
      createdAt: existing.createdAt || timestamp,
      updatedAt: timestamp,
      completedAt: timestamp,
      synced: false,
      syncState: "pending",
      syncedAt: null,
      lastError: null,
      queueItemId: null,
      achievementScore: Math.max(0, Math.floor(isFinite(score) ? score : 0)),
      achievement: achievement,
      learnedWords: learnedWords,
      hintMetrics: hintMetrics,
      answers: answers,
      hintsByWord: hintsByWord,
      backendPayload: backendPayload
    };
    all.puzzles[puzzleId] = entry;
    writeAll(target, all);
    return entry;
  }

  function markSynced(puzzleId, eventId, target, settings) {
    var all = readAll(target);
    var entry = objectOrEmpty(all.puzzles[String(puzzleId)]);
    if (!entry.puzzleId || (eventId && entry.eventId !== eventId)) {
      return entry;
    }
    if (entry.queueItemId) {
      removeQueued(entry.queueItemId, target, settings);
    }
    entry.synced = true;
    entry.syncState = "synced";
    entry.syncedAt = now();
    entry.updatedAt = entry.syncedAt;
    entry.lastError = null;
    entry.queueItemId = null;
    all.puzzles[String(puzzleId)] = entry;
    writeAll(target, all);
    return entry;
  }

  function markPending(puzzleId, eventId, error, queueItemId, target) {
    var all = readAll(target);
    var entry = objectOrEmpty(all.puzzles[String(puzzleId)]);
    if (!entry.puzzleId || (eventId && entry.eventId !== eventId)) {
      return entry;
    }
    entry.synced = false;
    entry.syncState = "pending";
    entry.updatedAt = now();
    entry.lastError = error ? String(error.message || error) : null;
    if (queueItemId) {
      entry.queueItemId = queueItemId;
    }
    all.puzzles[String(puzzleId)] = entry;
    writeAll(target, all);
    return entry;
  }

  function tokenFor(target, settings) {
    if (settings && settings.token !== undefined) {
      return settings.token;
    }
    var current = target || root || {};
    if (current.CruciStorage && typeof current.CruciStorage.getSession === "function") {
      return current.CruciStorage.getSession();
    }
    if (current.CruciStorage && typeof current.CruciStorage.getToken === "function") {
      return current.CruciStorage.getToken();
    }
    return null;
  }

  function requesterFor(target, settings) {
    if (settings && typeof settings.request === "function") {
      return settings.request;
    }
    var current = target || root || {};
    if (current.CruciApi && typeof current.CruciApi.request === "function") {
      return function (url, config) {
        return current.CruciApi.request(url, config);
      };
    }
    return null;
  }

  function syncPending(options, target) {
    var settings = objectOrEmpty(options);
    var current = target || root || {};
    var keys = Object.keys(readAll(target).puzzles);
    var summary = { synced: [], queued: [], skipped: [], failed: [], responses: {} };

    function queueFor(entry) {
      return enqueueEntry(entry, target, settings);
    }

    function process(index) {
      if (index >= keys.length) {
        return Promise.resolve(summary);
      }
      var puzzleId = keys[index];
      var entry = getEntry(puzzleId, target);
      if (!entry.puzzleId || isSynced(entry)) {
        summary.skipped.push(puzzleId);
        return process(index + 1);
      }
      var online = settings.onLine;
      if (online === undefined) {
        online = current.navigator ? current.navigator.onLine : false;
      }
      var requester = requesterFor(target, settings);
      if (!online || !tokenFor(target, settings) || !requester) {
        var queued = queueFor(entry);
        if (queued && queued.id) {
          markPending(puzzleId, entry.eventId, null, queued.id, target);
        }
        summary.queued.push(puzzleId);
        return process(index + 1);
      }
      if (entry.queueItemId) {
        removeQueued(entry.queueItemId, target, settings);
      }
      return Promise.resolve()
        .then(function () {
          return requester("/api/puzzles/" + puzzleId + "/progress", {
            method: "POST",
            body: objectOrEmpty(entry.backendPayload)
          });
        })
        .then(function (response) {
          markSynced(puzzleId, entry.eventId, target, settings);
          summary.synced.push(puzzleId);
          summary.responses[puzzleId] = response && response.data !== undefined ? response.data : response;
        })
        .catch(function (error) {
          var failedQueued = queueFor(entry);
          markPending(puzzleId, entry.eventId, error, failedQueued && failedQueued.id, target);
          summary.queued.push(puzzleId);
          summary.failed.push(puzzleId);
        })
        .then(function () {
          return process(index + 1);
        });
    }

    return process(0);
  }

  function syncCompletion(payload, options, target) {
    var entry = recordCompletion(payload, target);
    if (!entry) {
      return Promise.resolve(null);
    }
    return syncPending(options, target).then(function (summary) {
      return {
        entry: getEntry(entry.puzzleId, target),
        summary: summary,
        data: summary.responses[entry.puzzleId] || null
      };
    });
  }

  return {
    KEY: KEY,
    SCHEMA_VERSION: SCHEMA_VERSION,
    getAll: function (target) {
      return readAll(target);
    },
    getEntry: getEntry,
    recordCompletion: recordCompletion,
    markSynced: markSynced,
    markPending: markPending,
    syncPending: syncPending,
    retryPending: syncPending,
    syncCompletion: syncCompletion
  };
});
