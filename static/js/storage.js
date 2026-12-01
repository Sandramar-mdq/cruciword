(function () {
  "use strict";

  var KEYS = Object.freeze({
    theme: "cruciword:theme",
    progress: "cruciword:progress",
    queue: "cruciword:sync-queue",
    session: "cruciword:session",
    classrooms: "cruciword:classrooms",
    wordLists: "cruciword:classroom-word-lists",
    classroomProgress: "cruciword:classroom-progress",
    audio: "cruciword:clues-audio",
    ambientMuted: "cruciword_audio_muted"
  });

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

  var api = {
    keys: KEYS,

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

    getProgress: function () {
      return objectOrEmpty(read(KEYS.progress, {}));
    },

    getPuzzleProgress: function (puzzleId) {
      return objectOrEmpty(api.getProgress()[puzzleId]);
    },

    saveProgress: function (puzzleId, patch) {
      var all = api.getProgress();
      var previous = objectOrEmpty(all[puzzleId]);
      var updated = Object.assign({}, previous, objectOrEmpty(patch), {
        updatedAt: new Date().toISOString()
      });
      all[puzzleId] = updated;
      write(KEYS.progress, all);
      return updated;
    },

    clearProgress: function () {
      return write(KEYS.progress, {});
    },

    getQueue: function () {
      return arrayOrEmpty(read(KEYS.queue, []));
    },

    enqueue: function (payload) {
      var request = objectOrEmpty(payload);
      var item = {
        id: newId(),
        url: String(request.url || ""),
        method: String(request.method || "POST").toUpperCase(),
        body: request.body === undefined ? null : request.body,
        createdAt: new Date().toISOString()
      };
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
