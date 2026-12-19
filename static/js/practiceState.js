(function () {
  "use strict";

  var syncTimer = null;
  var GLOBAL_LIST_MAX_WORDS = 5;
  var GLOBAL_LIST_TITLE_PATTERN = /\(lista\s+(\d+)\)(?:\s*#\d+)?\s*$/i;

  function store() {
    return window.CruciStorage;
  }

  function api() {
    return window.CruciApi;
  }

  function currentUser() {
    var client = api();
    return client && typeof client.currentUser === "function"
      ? client.currentUser()
      : null;
  }

  function currentScope() {
    var user = currentUser();
    return user && user.id !== undefined && user.id !== null
      ? "user:" + String(user.id)
      : "guest";
  }

  function syncScope() {
    var storage = store();
    if (storage && typeof storage.setScope === "function") {
      storage.setScope(currentScope());
    }
  }

  function dispatch(name, detail) {
    if (
      typeof document !== "undefined" &&
      typeof document.dispatchEvent === "function" &&
      typeof CustomEvent === "function"
    ) {
      document.dispatchEvent(new CustomEvent(name, { detail: detail || {} }));
    }
  }

  function normalizeSelection(value) {
    if (!value || typeof value !== "object") {
      return null;
    }
    var packId = value.pack_id || value.packId;
    var blockId = value.block_id || value.blockId;
    var miniId = value.mini_id || value.miniId;
    var source =
      value.source === "packs" || packId || blockId || miniId
        ? "packs"
        : "puzzles";
    var puzzleId =
      value.puzzle_id !== undefined
        ? value.puzzle_id
        : value.puzzleId !== undefined
          ? value.puzzleId
          : value.id;
    return {
      source: source,
      level: String(value.level || value.cefr_level || ""),
      puzzle_id:
        source === "packs" || puzzleId === undefined || puzzleId === null
          ? null
          : String(puzzleId),
      pack_id: packId ? String(packId) : null,
      block_id: blockId ? String(blockId) : null,
      mini_id: miniId ? String(miniId) : null
    };
  }

  function selectionFromDetail(detail) {
    if (!detail || typeof detail !== "object") {
      return null;
    }
    if (detail.pack_context) {
      return normalizeSelection({
        source: "packs",
        level: detail.cefr_level,
        pack_id: detail.pack_context.packId || detail.pack_context.pack_id,
        block_id: detail.pack_context.blockId || detail.pack_context.block_id,
        mini_id: detail.pack_context.miniId || detail.pack_context.mini_id
      });
    }
    return normalizeSelection({
      source: "puzzles",
      level: detail.cefr_level,
      puzzle_id: detail.id
    });
  }

  function selectionFor(value) {
    if (value && typeof value === "object" && value.grid_size) {
      return selectionFromDetail(value);
    }
    return normalizeSelection(value);
  }

  function key(selection) {
    var value = selectionFor(selection);
    if (!value) {
      return "";
    }
    if (value.source === "packs") {
      if (!value.pack_id || !value.block_id || !value.mini_id) {
        return "";
      }
      return "pack:" + value.pack_id + ":" + value.block_id + ":" + value.mini_id;
    }
    return value.puzzle_id ? String(value.puzzle_id) : "";
  }

  function current() {
    var storage = store();
    if (!storage || typeof storage.getPractice !== "function") {
      return null;
    }
    return normalizeSelection(storage.getPractice());
  }

  function snapshotFor(value) {
    var storage = store();
    var selection = selectionFor(value) || current();
    var itemKey = key(selection);
    if (!storage || typeof storage.getPuzzleProgress !== "function" || !itemKey) {
      return {};
    }
    return storage.getPuzzleProgress(itemKey);
  }

  function accountNode(selector) {
    return typeof document !== "undefined" && typeof document.querySelector === "function"
      ? document.querySelector(selector)
      : null;
  }

  function filledCells(record) {
    var letters = record && record.letters;
    if (!letters || typeof letters !== "object") {
      return 0;
    }
    return Object.keys(letters).filter(function (letterKey) {
      return String(letters[letterKey] || "").trim().length > 0;
    }).length;
  }

  function selectionTitle(selection, detail) {
    if (detail && detail.title) {
      return String(detail.title);
    }
    if (selection.source === "packs") {
      return (
        "Pack " +
        String(selection.pack_id || "") +
        " / " +
        String(selection.block_id || "") +
        " / " +
        String(selection.mini_id || "")
      );
    }
    return selection.puzzle_id ? "Crucigrama " + String(selection.puzzle_id) : "Tu práctica";
  }

  function practiceStateLabel(record, best, total) {
    if (record && record.completed === true) {
      return "Completado";
    }
    if (best > 0 || (total > 0 && filledCells(record) > 0)) {
      return "En curso";
    }
    return "Sin empezar";
  }

  function renderAccountPractice() {
    var panel = accountNode("[data-account-practice]");
    if (!panel) {
      return;
    }
    var user = currentUser();
    var role = user && user.role ? String(user.role).toLowerCase() : null;
    if (!user || role !== "student") {
      panel.hidden = true;
      return;
    }
    panel.hidden = false;
    var levelNode = accountNode("[data-account-level]");
    var progressNode = accountNode("[data-account-progress]");
    var selection = current();
    if (!selection) {
      if (levelNode) {
        levelNode.textContent = "NIVEL CEFR: —";
      }
      if (progressNode) {
        progressNode.textContent =
          "Sin práctica guardada todavía. Elige un crucigrama o un pack para empezar.";
      }
      return;
    }
    var record = snapshotFor(selection) || {};
    var detail = record.detail || null;
    var level = String(selection.level || (detail && detail.cefr_level) || "");
    var source = selection.source === "packs" ? "Pack" : "Curso";
    var total = Number(record.totalWords) || (detail && detail.clues ? detail.clues.length : 0);
    var best = Number(record.bestScore) || 0;
    var cells = filledCells(record);
    var parts = [source + " · " + selectionTitle(selection, detail)];
    if (total > 0) {
      parts.push(best + " de " + total + " palabras");
    } else if (cells > 0) {
      parts.push(cells + " casillas escritas");
    }
    parts.push(practiceStateLabel(record, best, total));
    if (levelNode) {
      levelNode.textContent = "NIVEL CEFR: " + (level || "—");
    }
    if (progressNode) {
      progressNode.textContent = parts.join(" · ");
    }
  }

  function saveSelection(selection) {
    var storage = store();
    var value = normalizeSelection(selection);
    if (!storage || typeof storage.savePractice !== "function" || !value) {
      return null;
    }
    if (!key(value)) {
      return null;
    }
    storage.savePractice(value);
    scheduleSync(value);
    dispatch("cruciword:practicechange", { selection: value });
    return value;
  }

  function saveSnapshot(detail, snapshot) {
    var storage = store();
    var selection = selectionFromDetail(detail);
    var itemKey = key(selection);
    if (!storage || typeof storage.saveProgress !== "function" || !itemKey) {
      return null;
    }
    var record = storage.saveProgress(itemKey, snapshot);
    scheduleSync(selection);
    dispatch("cruciword:practicechange", {
      selection: selection,
      snapshot: record
    });
    return record;
  }

  function globalListIdFromDetail(detail) {
    if (!detail || typeof detail !== "object" || detail.pack_context) {
      return null;
    }
    if (detail.classroom_id !== null && detail.classroom_id !== undefined) {
      return null;
    }
    var match = GLOBAL_LIST_TITLE_PATTERN.exec(String(detail.title || "").trim());
    if (!match) {
      return null;
    }
    var id = parseInt(match[1], 10);
    return isFinite(id) && id > 0 ? id : null;
  }

  function isStaleGlobalDetail(detail) {
    if (!globalListIdFromDetail(detail)) {
      return false;
    }
    var clues = Array.isArray(detail.clues) ? detail.clues : [];
    return clues.length > GLOBAL_LIST_MAX_WORDS;
  }

  function getCachedDetail(value) {
    var record = snapshotFor(value || current());
    var detail = record && record.detail ? record.detail : null;
    return isStaleGlobalDetail(detail) ? null : detail;
  }

  function timestamp(value) {
    if (!value) {
      return 0;
    }
    var stamp = value.updated_at || value.updatedAt || value;
    var parsed = Date.parse(String(stamp));
    return isFinite(parsed) ? parsed : 0;
  }

  function remotePayload(selection) {
    var value = selectionFor(selection) || current();
    if (!value || !key(value)) {
      return null;
    }
    return {
      selection: {
        source: value.source,
        level: value.level || null,
        puzzle_id: value.puzzle_id,
        pack_id: value.pack_id,
        block_id: value.block_id,
        mini_id: value.mini_id
      },
      snapshot: snapshotFor(value),
      client_updated_at: new Date().toISOString()
    };
  }

  function pushRemote(selection) {
    var client = api();
    var payload = remotePayload(selection);
    if (
      !client ||
      typeof client.savePractice !== "function" ||
      !currentUser() ||
      !payload
    ) {
      return Promise.resolve(null);
    }
    return client.savePractice(payload).catch(function () {
      return null;
    });
  }

  function scheduleSync(selection) {
    if (!currentUser()) {
      return;
    }
    if (syncTimer) {
      window.clearTimeout(syncTimer);
    }
    syncTimer = window.setTimeout(function () {
      syncTimer = null;
      pushRemote(selection);
    }, 700);
  }

  function applyRemote(remote) {
    var storage = store();
    if (!storage || !remote || !remote.selection) {
      return false;
    }
    var selection = normalizeSelection(remote.selection);
    var itemKey = key(selection);
    if (!selection || !itemKey) {
      return false;
    }
    if (
      remote.snapshot &&
      typeof remote.snapshot === "object" &&
      isStaleGlobalDetail(remote.snapshot.detail)
    ) {
      return false;
    }
    if (typeof storage.savePractice === "function") {
      storage.savePractice(selection);
    }
    if (
      remote.snapshot &&
      typeof remote.snapshot === "object" &&
      typeof storage.saveProgress === "function"
    ) {
      storage.saveProgress(itemKey, remote.snapshot);
    }
    dispatch("cruciword:practicerestored", {
      selection: selection,
      snapshot: remote.snapshot || {}
    });
    return true;
  }

  function pullRemote() {
    var client = api();
    if (
      !client ||
      typeof client.getPractice !== "function" ||
      !currentUser()
    ) {
      return Promise.resolve(null);
    }
    return client
      .getPractice()
      .then(function (remote) {
        if (!remote || !remote.selection) {
          var localSelection = current();
          if (localSelection) {
            scheduleSync(localSelection);
          }
          return null;
        }
        var localSelection = current();
        var localSnapshot = snapshotFor(localSelection);
        var localAt = Math.max(
          timestamp(localSelection),
          timestamp(localSnapshot)
        );
        var remoteAt = Math.max(
          timestamp(remote.selection),
          timestamp(remote.snapshot)
        );
        if (!localSelection || !key(localSelection) || remoteAt >= localAt) {
          applyRemote(remote);
        } else {
          scheduleSync(localSelection);
        }
        return remote;
      })
      .catch(function () {
        return null;
      });
  }

  function syncNow(selection) {
    if (syncTimer) {
      window.clearTimeout(syncTimer);
      syncTimer = null;
    }
    return pushRemote(selection);
  }

  window.CruciPractice = {
    scope: currentScope,
    setScope: syncScope,
    current: current,
    key: key,
    selectionFromDetail: selectionFromDetail,
    normalizeSelection: normalizeSelection,
    globalListIdFromDetail: globalListIdFromDetail,
    isStaleGlobalDetail: isStaleGlobalDetail,
    snapshotFor: snapshotFor,
    saveSelection: saveSelection,
    saveSnapshot: saveSnapshot,
    getCachedDetail: getCachedDetail,
    pullRemote: pullRemote,
    syncNow: syncNow
  };

  syncScope();
  renderAccountPractice();

  if (typeof document !== "undefined" && typeof document.addEventListener === "function") {
    document.addEventListener("cruciword:authchange", function () {
      syncScope();
      if (currentUser()) {
        var remote = pullRemote();
        if (remote && typeof remote.then === "function") {
          remote.then(function () {
            renderAccountPractice();
          });
        } else {
          renderAccountPractice();
        }
      } else {
        dispatch("cruciword:practicescopechange", {
          scope: currentScope()
        });
        renderAccountPractice();
      }
    });
    document.addEventListener("cruciword:practicechange", renderAccountPractice);
    document.addEventListener("cruciword:practicerestored", renderAccountPractice);
  }
}());
