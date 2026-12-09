(function () {
  "use strict";

  var KEYS = Object.freeze({
    theme: "cruciword:theme",
    progress: "cruciword:progress",
    practice: "cruciword:practice",
    queue: "cruciword:sync-queue",
    session: "cruciword:session",
    profile: "cruciword:profile",
    classrooms: "cruciword:classrooms",
    wordLists: "cruciword:classroom-word-lists",
    classroomProgress: "cruciword:classroom-progress",
    audio: "cruciword:clues-audio",
    ambientMuted: "cruciword_audio_muted",
    feedback: "cruciword:feedback",
    feedbackSurvey: "cruciword:feedback-survey",
    feedbackQueue: "cruciword:feedback-queue",
    telemetryAnonId: "cruciword:telemetry-anon-id",
    telemetryAnonQueue: "cruciword:telemetry-anon-queue",
    telemetryAuthQueue: "cruciword:telemetry-auth-queue"
  });

  var FEEDBACK_VALUES = Object.freeze({
    util: true,
    masomenos: true,
    nomejor: true,
    yes: true,
    no: true
  });

  var activeScope = "guest";

  function read(key, fallback) {
    try {
      var raw = window.localStorage.getItem(key);
      return raw === null ? fallback : JSON.parse(raw);
    } catch (error) {
      return fallback;
    }
  }

  function write(key, value) {
    try {
      window.localStorage.setItem(key, JSON.stringify(value));
      return true;
    } catch (error) {
      return false;
    }
  }

  function objectOrEmpty(value) {
    return value !== null && typeof value === "object" && !Array.isArray(value)
      ? value
      : {};
  }

  function arrayOrEmpty(value) {
    return Array.isArray(value) ? value : [];
  }

  function newId() {
    if (window.crypto && typeof window.crypto.randomUUID === "function") {
      return window.crypto.randomUUID();
    }
    return Date.now().toString(36) + Math.random().toString(36).slice(2);
  }

  function normalizeScope(scope) {
    var value = String(scope || "guest");
    if (value === "guest") {
      return "guest";
    }
    var id = value.replace(/^user:/, "").replace(/[^A-Za-z0-9_-]/g, "");
    return id ? "user:" + id : "guest";
  }

  function scopeSuffix(scope) {
    var value = normalizeScope(scope || activeScope);
    return value === "guest" ? "" : ":" + value;
  }

  function scopedKey(base, scope) {
    return base + scopeSuffix(scope);
  }

  function currentOwnerId() {
    var value = normalizeScope(activeScope);
    return value === "guest" ? null : value.replace(/^user:/, "");
  }

  function migrateLegacyProgress(scope) {
    var value = normalizeScope(scope);
    if (value === "guest") {
      return false;
    }
    var target = scopedKey(KEYS.progress, value);
    try {
      if (window.localStorage.getItem(target) !== null) {
        return false;
      }
    } catch (error) {
      return false;
    }
    var legacy = read(KEYS.progress, null);
    if (legacy === null || typeof legacy !== "object" || Array.isArray(legacy)) {
      return false;
    }
    if (!Object.keys(legacy).length) {
      return false;
    }
    return write(target, legacy);
  }

  function migrateLegacyPractice(scope) {
    var value = normalizeScope(scope);
    if (value === "guest") {
      return false;
    }
    var target = scopedKey(KEYS.practice, value);
    try {
      if (window.localStorage.getItem(target) !== null) {
        return false;
      }
    } catch (error) {
      return false;
    }
    var legacy = read(KEYS.practice, null);
    if (legacy === null || typeof legacy !== "object" || Array.isArray(legacy)) {
      return false;
    }
    if (!Object.keys(legacy).length) {
      return false;
    }
    return write(target, legacy);
  }

  var api = {
    keys: KEYS,

    setScope: function (scope) {
      activeScope = normalizeScope(scope);
      migrateLegacyProgress(activeScope);
      migrateLegacyPractice(activeScope);
      return activeScope;
    },

    getScope: function () {
      return activeScope;
    },

    getOwnerId: function () {
      return currentOwnerId();
    },

    getTheme: function () {
      return read(KEYS.theme, null);
    },

    setTheme: function (themeId) {
      return write(KEYS.theme, themeId);
    },

    getSession: function () {
      return read(KEYS.session, null);
    },

    setSession: function (token) {
      return write(KEYS.session, token);
    },

    clearSession: function () {
      return write(KEYS.session, null);
    },

    getProfile: function () {
      var profile = read(KEYS.profile, null);
      return profile && typeof profile === "object" ? profile : null;
    },

    setProfile: function (profile) {
      return write(KEYS.profile, profile || null);
    },

    clearProfile: function () {
      return write(KEYS.profile, null);
    },

    getAudio: function () {
      return read(KEYS.audio, false) === true;
    },

    setAudio: function (enabled) {
      return write(KEYS.audio, enabled === true);
    },

    getAmbientMuted: function () {
      return read(KEYS.ambientMuted, true) === true;
    },

    setAmbientMuted: function (muted) {
      return write(KEYS.ambientMuted, muted === true);
    },

    getFeedback: function () {
      var value = read(KEYS.feedback, null);
      return typeof value === "string" && FEEDBACK_VALUES[value] ? value : null;
    },

    setFeedback: function (value) {
      if (value === null || value === undefined || value === "") {
        return write(KEYS.feedback, null);
      }
      if (typeof value !== "string" || !FEEDBACK_VALUES[value]) {
        return false;
      }
      return write(KEYS.feedback, value);
    },

    getFeedbackSurvey: function () {
      var value = objectOrEmpty(read(KEYS.feedbackSurvey, {}));
      var choice = value.choice === "yes" || value.choice === "no" ? value.choice : null;
      var suggestion = typeof value.suggestion === "string" ? value.suggestion.slice(0, 280) : "";
      return { choice: choice, suggestion: suggestion, updatedAt: value.updatedAt || null };
    },

    setFeedbackSurvey: function (value) {
      var next = objectOrEmpty(value);
      var choice = next.choice === "yes" || next.choice === "no" ? next.choice : null;
      var suggestion = typeof next.suggestion === "string"
        ? next.suggestion.replace(/\s+/g, " ").trim().slice(0, 280)
        : "";
      return write(KEYS.feedbackSurvey, {
        choice: choice,
        suggestion: suggestion,
        updatedAt: next.updatedAt || new Date().toISOString()
      });
    },

    getFeedbackQueue: function () {
      return arrayOrEmpty(read(KEYS.feedbackQueue, []));
    },

    enqueueFeedback: function (payload) {
      var body = objectOrEmpty(payload);
      var id = String(body.client_event_id || newId());
      body.client_event_id = id;
      var queue = arrayOrEmpty(read(KEYS.feedbackQueue, []));
      var exists = queue.some(function (item) {
        return item && item.body && String(item.body.client_event_id) === id;
      });
      if (!exists) {
        queue.push({
          id: id,
          url: "/api/feedback",
          method: "POST",
          body: body,
          createdAt: new Date().toISOString()
        });
        write(KEYS.feedbackQueue, queue);
      }
      return body;
    },

    removeFeedbackQueued: function (id) {
      var queue = arrayOrEmpty(read(KEYS.feedbackQueue, [])).filter(function (item) {
        return String(item && item.id) !== String(id);
      });
      return write(KEYS.feedbackQueue, queue);
    },

    getTelemetryAnonId: function () {
      var existing = read(KEYS.telemetryAnonId, null);
      if (typeof existing === "string" && existing.trim()) {
        return existing;
      }
      var created = newId();
      write(KEYS.telemetryAnonId, created);
      return created;
    },

    getTelemetryQueue: function (channel) {
      var key = channel === "auth" ? KEYS.telemetryAuthQueue : KEYS.telemetryAnonQueue;
      return arrayOrEmpty(read(key, []));
    },

    enqueueTelemetry: function (channel, payload) {
      var key = channel === "auth" ? KEYS.telemetryAuthQueue : KEYS.telemetryAnonQueue;
      var body = objectOrEmpty(payload);
      var id = String(body.event_id || newId());
      body.event_id = id;
      var queue = arrayOrEmpty(read(key, []));
      var exists = queue.some(function (item) {
        return item && item.body && String(item.body.event_id) === id;
      });
      if (!exists) {
        queue.push({
          id: id,
          body: body,
          createdAt: new Date().toISOString()
        });
        write(key, queue);
      }
      return body;
    },

    removeTelemetryQueued: function (channel, id) {
      var key = channel === "auth" ? KEYS.telemetryAuthQueue : KEYS.telemetryAnonQueue;
      var queue = arrayOrEmpty(read(key, [])).filter(function (item) {
        return String(item && item.id) !== String(id);
      });
      return write(key, queue);
    },

    getClassroomCache: function () {
      return objectOrEmpty(read(KEYS.classrooms, {}));
    },

    getClassroomList: function (role) {
      var cache = api.getClassroomCache();
      return arrayOrEmpty(objectOrEmpty(cache.lists)[role]);
    },

    saveClassroomList: function (role, classrooms) {
      var cache = api.getClassroomCache();
      var lists = objectOrEmpty(cache.lists);
      lists[role] = arrayOrEmpty(classrooms);
      cache.lists = lists;
      write(KEYS.classrooms, cache);
      return lists[role];
    },

    getClassroomDetail: function (classroomId) {
      var cache = api.getClassroomCache();
      return objectOrEmpty(objectOrEmpty(cache.details)[String(classroomId)]);
    },

    saveClassroomDetail: function (classroom) {
      var cache = api.getClassroomCache();
      var details = objectOrEmpty(cache.details);
      var item = objectOrEmpty(classroom);
      if (item.id !== undefined) {
        details[String(item.id)] = item;
        cache.details = details;
        write(KEYS.classrooms, cache);
      }
      return item;
    },

    clearClassroomCache: function () {
      return write(KEYS.classrooms, {});
    },

    getClassroomWordListCache: function () {
      return objectOrEmpty(read(KEYS.wordLists, {}));
    },

    getClassroomWordLists: function (classroomId) {
      var cache = api.getClassroomWordListCache();
      return arrayOrEmpty(objectOrEmpty(cache.assignments)[String(classroomId)]);
    },

    saveClassroomWordLists: function (classroomId, wordLists) {
      var cache = api.getClassroomWordListCache();
      var assignments = objectOrEmpty(cache.assignments);
      assignments[String(classroomId)] = arrayOrEmpty(wordLists);
      cache.assignments = assignments;
      write(KEYS.wordLists, cache);
      return assignments[String(classroomId)];
    },

    getWordListCatalog: function () {
      return arrayOrEmpty(api.getClassroomWordListCache().catalog);
    },

    saveWordListCatalog: function (wordLists) {
      var cache = api.getClassroomWordListCache();
      cache.catalog = arrayOrEmpty(wordLists);
      write(KEYS.wordLists, cache);
      return cache.catalog;
    },

    getClassroomPuzzles: function (classroomId) {
      var cache = api.getClassroomWordListCache();
      return arrayOrEmpty(objectOrEmpty(cache.puzzles)[String(classroomId)]);
    },

    saveClassroomPuzzles: function (classroomId, puzzles) {
      var cache = api.getClassroomWordListCache();
      var byClassroom = objectOrEmpty(cache.puzzles);
      byClassroom[String(classroomId)] = arrayOrEmpty(puzzles);
      cache.puzzles = byClassroom;
      write(KEYS.wordLists, cache);
      return byClassroom[String(classroomId)];
    },

    clearClassroomWordListCache: function () {
      return write(KEYS.wordLists, {});
    },

    getClassroomProgressCache: function () {
      return objectOrEmpty(read(KEYS.classroomProgress, {}));
    },

    getClassroomProgress: function (classroomId) {
      var cache = api.getClassroomProgressCache();
      return objectOrEmpty(objectOrEmpty(cache.snapshots)[String(classroomId)]);
    },

    saveClassroomProgress: function (classroomId, snapshot) {
      var cache = api.getClassroomProgressCache();
      var snapshots = objectOrEmpty(cache.snapshots);
      snapshots[String(classroomId)] = objectOrEmpty(snapshot);
      cache.snapshots = snapshots;
      write(KEYS.classroomProgress, cache);
      return snapshots[String(classroomId)];
    },

    clearClassroomProgressCache: function () {
      return write(KEYS.classroomProgress, {});
    },

    getProgress: function (scope) {
      return objectOrEmpty(read(scopedKey(KEYS.progress, scope || activeScope), {}));
    },

    getPuzzleProgress: function (puzzleId, scope) {
      return objectOrEmpty(api.getProgress(scope)[puzzleId]);
    },

    saveProgress: function (puzzleId, patch, scope) {
      var all = api.getProgress(scope);
      var previous = objectOrEmpty(all[puzzleId]);
      var updated = Object.assign({}, previous, objectOrEmpty(patch), {
        updatedAt: new Date().toISOString()
      });
      all[puzzleId] = updated;
      write(scopedKey(KEYS.progress, scope || activeScope), all);
      return updated;
    },

    clearProgress: function (scope) {
      return write(scopedKey(KEYS.progress, scope || activeScope), {});
    },

    getPractice: function (scope) {
      var practice = read(scopedKey(KEYS.practice, scope || activeScope), null);
      return practice && typeof practice === "object" ? practice : null;
    },

    savePractice: function (practice, scope) {
      var value = objectOrEmpty(practice);
      write(scopedKey(KEYS.practice, scope || activeScope), value);
      return value;
    },

    clearPractice: function (scope) {
      return write(scopedKey(KEYS.practice, scope || activeScope), null);
    },

    getQueue: function () {
      return arrayOrEmpty(read(KEYS.queue, []));
    },

    enqueue: function (payload, ownerId) {
      var request = objectOrEmpty(payload);
      var owner = ownerId === undefined ? currentOwnerId() : ownerId;
      var item = {
        id: newId(),
        url: String(request.url || ""),
        method: String(request.method || "POST").toUpperCase(),
        body: request.body === undefined ? null : request.body,
        createdAt: new Date().toISOString()
      };
      if (owner !== null && owner !== undefined && String(owner).length) {
        item.owner_id = String(owner);
      }
      var queue = api.getQueue();
      queue.push(item);
      write(KEYS.queue, queue);
      return item;
    },

    removeQueued: function (id) {
      var queue = api.getQueue().filter(function (item) {
        return item.id !== id;
      });
      return write(KEYS.queue, queue);
    },

    clearQueue: function () {
      return write(KEYS.queue, []);
    }
  };

  window.CruciStorage = api;
}());
