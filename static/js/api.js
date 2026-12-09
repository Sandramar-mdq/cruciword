(function () {
  "use strict";

  var state = { token: null, user: null, flushing: false };

  function store() {
    return window.CruciStorage;
  }

  function getToken() {
    if (!state.token && store()) {
      state.token = store().getSession();
    }
    return state.token;
  }

  function setToken(token) {
    state.token = token;
    if (store()) {
      store().setSession(token);
    }
  }

  function clearSession() {
    state.token = null;
    state.user = null;
    if (store()) {
      store().clearSession();
      if (typeof store().clearProfile === "function") {
        store().clearProfile();
      }
    }
  }

  function authStatus(message) {
    var element = document.getElementById("cw-auth-status");
    if (element) {
      element.textContent = message;
    }
  }

  function authConfirm(message) {
    var element = document.querySelector("[data-auth-confirm]");
    if (!element) {
      return;
    }
    var text = message ? String(message) : "";
    element.textContent = text;
    element.hidden = !text;
  }

  function syncStatus(message) {
    var element = document.getElementById("cw-sync-status");
    if (element) {
      element.textContent = message;
    }
  }

  function pendingSyncCount() {
    var storage = store();
    if (!storage || typeof storage.getQueue !== "function") {
      return 0;
    }
    var queue = storage.getQueue() || [];
    var owner = ownerId();
    return queue.filter(function (item) {
      if (!item) {
        return false;
      }
      if (!item.owner_id) {
        return owner === null;
      }
      return owner !== null && String(item.owner_id) === owner;
    }).length;
  }

  function updateAuthUI() {
    var loggedIn = !!state.user;
    var logout = document.querySelector("[data-auth-logout]");
    if (logout) {
      logout.hidden = !loggedIn;
    }
    var badge = document.querySelector("[data-role-badge]");
    if (badge) {
      badge.hidden = !loggedIn;
      badge.textContent = loggedIn
        ? "Rol: " + String(currentRole() || "student").toUpperCase()
        : "";
    }
    var kicker = document.querySelector("[data-auth-kicker]");
    if (kicker) {
      kicker.textContent = loggedIn ? "Sesión activa" : "Opcional";
    }
    var title = document.querySelector("[data-auth-title]");
    if (title) {
      title.textContent = loggedIn ? "Tu progreso guardado" : "Guarda tu progreso";
    }
    var lead = document.querySelector("[data-auth-lead]");
    if (lead) {
      lead.textContent = loggedIn
        ? "Tu cuenta está lista para guardar y sincronizar tus partidas en este dispositivo."
        : "Puedes jugar sin cuenta. Si quieres llevar tus partidas a otro dispositivo, entra o crea una cuenta cuando quieras.";
    }
    var registerButton = document.querySelector('[data-auth-submit="register"]');
    if (registerButton) {
      registerButton.hidden = loggedIn;
    }
    var pending = document.querySelector("[data-auth-pending]");
    if (pending) {
      var count = loggedIn ? pendingSyncCount() : 0;
      pending.hidden = count <= 0;
      pending.textContent = count > 0
        ? "Tienes " + count + (count === 1 ? " partida pendiente" : " partidas pendientes") + " por sincronizar."
        : "";
    }
    authStatus(
      loggedIn
        ? "Sesión iniciada: " + state.user.username + ". Tus partidas se sincronizan solas."
        : "Juega libremente; la cuenta solo sirve para sincronizar."
    );
    if (!loggedIn) {
      authConfirm("");
    }
    document.dispatchEvent(
      new CustomEvent("cruciword:authchange", { detail: { user: state.user } })
    );
  }

  function currentUser() {
    return state.user;
  }

  function currentRole() {
    return state.user && state.user.role ? String(state.user.role).toLowerCase() : null;
  }

  function parseBody(response) {
    if (response.status === 204) {
      return Promise.resolve(null);
    }
    return response.json().catch(function () {
      return null;
    });
  }

  function apiError(response, body) {
    var detail = body && body.detail ? body.detail : "No se pudo completar la solicitud.";
    var message = typeof detail === "string" ? detail : "Revisa los datos e inténtalo de nuevo.";
    var error = new Error(message);
    error.status = response.status;
    error.detail = detail;
    return error;
  }

  function request(path, options) {
    var config = options || {};
    var headers = { Accept: "application/json" };
    var body = null;

    if (config.body !== undefined && config.body !== null) {
      headers["Content-Type"] = "application/json";
      body = JSON.stringify(config.body);
    }

    var token = config.auth === false ? null : getToken();
    if (token) {
      headers.Authorization = "Bearer " + token;
    }

    return fetch(path, {
      method: config.method || "GET",
      headers: headers,
      body: body,
      credentials: "same-origin"
    }).then(function (response) {
      return parseBody(response).then(function (payload) {
        if (!response.ok) {
          throw apiError(response, payload);
        }
        return { status: response.status, data: payload };
      });
    });
  }

  function restoreSession() {
    if (!getToken()) {
      updateAuthUI();
      return Promise.resolve(null);
    }

    return request("/api/users/me")
      .then(function (result) {
        state.user = result.data;
        if (store() && typeof store().setProfile === "function") {
          store().setProfile(state.user);
        }
        updateAuthUI();
        return state.user;
      })
      .catch(function (error) {
        if (error.status === 401) {
          clearSession();
          updateAuthUI();
          return null;
        }
        var cached =
          store() && typeof store().getProfile === "function"
            ? store().getProfile()
            : null;
        if (cached && cached.id !== undefined && cached.id !== null) {
          state.user = cached;
          updateAuthUI();
          return state.user;
        }
        updateAuthUI();
        return null;
      });
  }

  function login(credentials) {
    return request("/api/auth/login", {
      method: "POST",
      body: credentials,
      auth: false
    }).then(function (result) {
      var token = result.data && result.data.access_token;
      if (!token) {
        throw new Error("El servidor no devolvió una sesión válida.");
      }
      setToken(token);
      return restoreSession();
    });
  }

  function register(credentials) {
    return request("/api/auth/register", {
      method: "POST",
      body: credentials,
      auth: false
    }).then(function () {
      return login(credentials);
    });
  }

  function listClassrooms(role, includeArchived) {
    var path = role === "student" ? "/api/classrooms/enrolled" : "/api/classrooms";
    if (includeArchived === true && role !== "student") {
      path += "?include_archived=true";
    }
    return request(path).then(function (result) {
      return Array.isArray(result.data) ? result.data : [];
    });
  }

  function createClassroom(payload) {
    return request("/api/classrooms", {
      method: "POST",
      body: payload
    }).then(function (result) {
      return result.data;
    });
  }

  function joinClassroom(joinCode) {
    return request("/api/classrooms/join", {
      method: "POST",
      body: { join_code: joinCode }
    }).then(function (result) {
      return result.data;
    });
  }

  function getClassroom(classroomId) {
    var id = parseInt(classroomId, 10);
    if (!isFinite(id) || id <= 0) {
      return Promise.resolve(null);
    }
    return request("/api/classrooms/" + id).then(function (result) {
      return result.data;
    });
  }

  function updateClassroom(classroomId, payload) {
    var id = parseInt(classroomId, 10);
    if (!isFinite(id) || id <= 0) {
      return Promise.resolve(null);
    }
    return request("/api/classrooms/" + id, {
      method: "PATCH",
      body: payload
    }).then(function (result) {
      return result.data;
    });
  }

  function listWordLists() {
    return request("/api/word-lists").then(function (result) {
      return Array.isArray(result.data) ? result.data : [];
    });
  }

  function listClassroomLists(classroomId) {
    var id = parseInt(classroomId, 10);
    if (!isFinite(id) || id <= 0) {
      return Promise.resolve([]);
    }
    return request("/api/classrooms/" + id + "/lists").then(function (result) {
      return Array.isArray(result.data) ? result.data : [];
    });
  }

  function assignClassroomLists(classroomId, wordListIds) {
    var id = parseInt(classroomId, 10);
    var ids = Array.isArray(wordListIds) ? wordListIds : [];
    if (!isFinite(id) || id <= 0 || !ids.length) {
      return Promise.resolve([]);
    }
    return request("/api/classrooms/" + id + "/lists", {
      method: "POST",
      body: { word_list_ids: ids }
    }).then(function (result) {
      return Array.isArray(result.data) ? result.data : [];
    });
  }

  function unassignClassroomList(classroomId, listId) {
    var id = parseInt(classroomId, 10);
    var list = parseInt(listId, 10);
    if (!isFinite(id) || id <= 0 || !isFinite(list) || list <= 0) {
      return Promise.resolve(null);
    }
    return request("/api/classrooms/" + id + "/lists/" + list, {
      method: "DELETE"
    }).then(function () {
      return true;
    });
  }

  function listClassroomPuzzles(classroomId) {
    var id = parseInt(classroomId, 10);
    if (!isFinite(id) || id <= 0) {
      return Promise.resolve([]);
    }
    return request("/api/puzzles?classroom_id=" + encodeURIComponent(String(id)), {
      auth: false
    }).then(function (result) {
      return Array.isArray(result.data) ? result.data : [];
    });
  }

  function getClassroomProgress(classroomId) {
    var id = parseInt(classroomId, 10);
    if (!isFinite(id) || id <= 0) {
      return Promise.resolve(null);
    }
    return request("/api/classrooms/" + id + "/progress").then(function (result) {
      return result.data;
    });
  }

  function ownerId() {
    return state.user && state.user.id !== undefined && state.user.id !== null
      ? String(state.user.id)
      : null;
  }

  function enqueueProgress(puzzleId, payload) {
    if (!store()) {
      return null;
    }
    return store().enqueue(
      {
        url: "/api/puzzles/" + puzzleId + "/progress",
        method: "POST",
        body: payload
      },
      ownerId()
    );
  }

  function getPractice() {
    return request("/api/users/me/practice")
      .then(function (result) {
        return result.data;
      })
      .catch(function (error) {
        if (error.status === 401) {
          clearSession();
          updateAuthUI();
        }
        return null;
      });
  }

  function enqueuePractice(payload) {
    if (!store()) {
      return null;
    }
    return store().enqueue(
      {
        url: "/api/users/me/practice",
        method: "PUT",
        body: payload
      },
      ownerId()
    );
  }

  function savePractice(payload) {
    if (!getToken() || !navigator.onLine) {
      enqueuePractice(payload);
      return Promise.resolve({ queued: true });
    }
    return request("/api/users/me/practice", {
      method: "PUT",
      body: payload
    })
      .then(function (result) {
        return result.data;
      })
      .catch(function (error) {
        if (error.status === 401) {
          clearSession();
          updateAuthUI();
          return null;
        }
        enqueuePractice(payload);
        return { queued: true };
      });
  }

  function checkAnswers(puzzleId, answers) {
    var id = parseInt(puzzleId, 10);
    if (!isFinite(id) || id <= 0) {
      return Promise.resolve(null);
    }
    if (!navigator.onLine) {
      return Promise.resolve(null);
    }
    return request("/api/puzzles/" + id + "/check", {
      method: "POST",
      body: { answers: answers || {} },
      auth: false
    }).then(function (result) {
      return result.data;
    });
  }

  function listPacks() {
    return request("/api/packs", { auth: false }).then(function (result) {
      return Array.isArray(result.data) ? result.data : [];
    });
  }

  function packBlockPath(packId, blockId) {
    if (!packId || !blockId) {
      return null;
    }
    return (
      "/api/packs/" +
      encodeURIComponent(String(packId)) +
      "/blocks/" +
      encodeURIComponent(String(blockId))
    );
  }

  function getPackBlock(packId, blockId) {
    var path = packBlockPath(packId, blockId);
    if (!path) {
      return Promise.resolve(null);
    }
    return request(path, { auth: false }).then(function (result) {
      return result.data;
    });
  }

  function checkPackMini(packId, blockId, miniId, answers) {
    var path = packBlockPath(packId, blockId);
    if (!path || !miniId || !navigator.onLine) {
      return Promise.resolve(null);
    }
    return request(
      path + "/minis/" + encodeURIComponent(String(miniId)) + "/check",
      {
        method: "POST",
        body: { answers: answers || {} },
        auth: false
      }
    ).then(function (result) {
      return result.data;
    });
  }

  function submitProgress(puzzleId, letters, answers) {
    if (!puzzleId) {
      return Promise.resolve({ queued: false, error: "Crucigrama no válido." });
    }

    var id = parseInt(puzzleId, 10);
    var localOnly = !isFinite(id) || id <= 0;
    var word = String(letters || "")
      .toUpperCase()
      .replace(/[^A-Z]/g, "");
    var finalAnswers = answers && typeof answers === "object" ? answers : { "1_across": word };
    var payload = { answers: finalAnswers, power_mode_used: false, hints_used: 0 };

    if (store()) {
      store().saveProgress(String(puzzleId), { answers: finalAnswers, synced: false });
    }

    if (localOnly) {
      syncStatus("Progreso de práctica guardado en este dispositivo.");
      return Promise.resolve({ queued: false, localOnly: true });
    }

    var sync = window.CruciProgressSync;
    var board = window.CruciBoard;
    if (!sync || typeof sync.syncCompletion !== "function") {
      enqueueProgress(id, payload);
      syncStatus("Progreso guardado aquí. Se enviará al entrar o al volver la conexión.");
      return Promise.resolve({ queued: true });
    }

    var syncPayload = board && typeof board.buildSyncPayload === "function"
      ? board.buildSyncPayload()
      : {
          puzzleId: id,
          achievementScore: 0,
          achievement: null,
          learnedWords: [],
          hintMetrics: { totalHints: 0, byWord: {} },
          answers: finalAnswers,
          hintsByWord: {},
          backendPayload: payload
        };
    syncPayload.puzzleId = id;
    syncPayload.backendPayload = payload;

    return sync
      .syncCompletion(syncPayload, {
        token: getToken(),
        onLine: navigator.onLine,
        request: request
      })
      .then(function (result) {
        var synced = !!(result && result.entry && result.entry.synced === true);
        if (store()) {
          store().saveProgress(String(id), {
            answers: finalAnswers,
            synced: synced,
            result: result && result.data ? result.data : null
          });
        }
        if (synced && result.data && board && typeof board.applyProgress === "function") {
          board.applyProgress(result.data);
        }
        syncStatus(
          synced
            ? "Progreso sincronizado. " + ((result.data && result.data.message) || "")
            : "Progreso guardado aquí. Se enviará al entrar o al volver la conexión."
        );
        return { queued: !synced, data: synced ? result.data : null };
      })
      .catch(function () {
        syncStatus("No se pudo enviar ahora; tus respuestas siguen guardadas aquí.");
        return { queued: true, persisted: true };
      });
  }

  function flushQueue() {
    var owner = ownerId();
    if (!store() || state.flushing || !navigator.onLine || !getToken() || !owner) {
      return Promise.resolve(0);
    }

    var queue = store().getQueue().filter(function (item) {
      return !item.owner_id || String(item.owner_id) === owner;
    });
    if (!queue.length) {
      return Promise.resolve(0);
    }

    state.flushing = true;
    var sent = 0;

    function finish(message) {
      state.flushing = false;
      syncStatus(message);
      return Promise.resolve(sent);
    }

    function next(index) {
      if (index >= queue.length) {
        return finish(sent ? "Sincronizadas " + sent + " partidas." : "Todo al día.");
      }

      var item = queue[index];
      return request(item.url, {
        method: item.method || "POST",
        body: item.body
      })
        .then(function () {
          store().removeQueued(item.id);
          sent += 1;
          return next(index + 1);
        })
        .catch(function (error) {
          if (error.status === 401) {
            clearSession();
            updateAuthUI();
            return finish("Entra de nuevo para sincronizar tus partidas guardadas.");
          }
          return finish("Quedan partidas guardadas; se enviarán cuando vuelva la conexión.");
        });
    }

    return next(0);
  }

  function flushPending() {
    var tasks = [];
    var sync = window.CruciProgressSync;
    if (sync && typeof sync.syncPending === "function") {
      tasks.push(
        sync
          .syncPending({
            token: getToken(),
            onLine: navigator.onLine,
            request: request
          })
          .catch(function () {
            return null;
          })
      );
    }
    tasks.push(flushQueue());
    return Promise.all(tasks).then(function (results) {
      return results.reduce(function (sum, value) {
        return sum + (Number(value) || 0);
      }, 0);
    });
  }

  function loadPuzzles() {
    var select = document.querySelector("[data-puzzle-select]");
    if (!select) {
      return Promise.resolve([]);
    }

    return request("/api/puzzles", { auth: false })
      .then(function (result) {
        var puzzles = Array.isArray(result.data) ? result.data : [];
        if (!puzzles.length) {
          return puzzles;
        }
        select.innerHTML = "";
        puzzles.forEach(function (puzzle) {
          var option = document.createElement("option");
          option.value = puzzle.id;
          option.textContent = puzzle.title + " · " + puzzle.cefr_level;
          select.appendChild(option);
        });
        return puzzles;
      })
      .catch(function () {
        return [];
      });
  }

  function wire() {
    var form = document.querySelector("[data-auth-form]");
    if (form) {
      form.addEventListener("submit", function (event) {
        event.preventDefault();

        var submitter = event.submitter || document.activeElement;
        var mode =
          submitter && submitter.getAttribute
            ? submitter.getAttribute("data-auth-submit")
            : "login";
        var credentials = {
          username: form.elements.username.value.trim(),
          password: form.elements.password.value
        };
        var buttons = form.querySelectorAll("button");

        Array.prototype.forEach.call(buttons, function (button) {
          button.disabled = true;
        });
        authConfirm("");
        authStatus("Un momento...");

        var action = mode === "register" ? register(credentials) : login(credentials);
        action
          .then(function () {
            form.reset();
            updateAuthUI();
            authStatus(mode === "register" ? "Cuenta creada y sesión iniciada." : "Sesión iniciada.");
            authConfirm(
              mode === "register"
                ? "¡Cuenta creada! Tu sesión quedó activa como " +
                    credentials.username +
                    "."
                : ""
            );
            return flushPending();
          })
          .catch(function (error) {
            authStatus(error && error.message ? error.message : "No se pudo completar el acceso.");
          })
          .then(function () {
            Array.prototype.forEach.call(buttons, function (button) {
              button.disabled = false;
            });
          });
      });

      var logout = document.querySelector("[data-auth-logout]");
      if (logout) {
        logout.addEventListener("click", function () {
          clearSession();
          updateAuthUI();
          authConfirm("");
          authStatus("Sesión cerrada. Tu progreso local sigue aquí.");
        });
      }
    }

    var save = document.querySelector("[data-save-progress]");
    if (save) {
      save.addEventListener("click", function () {
        var select = document.querySelector("[data-puzzle-select]");
        var board = window.CruciBoard;
        var puzzleId =
          board && typeof board.getPuzzleId === "function"
            ? board.getPuzzleId()
            : select
              ? select.value
              : "1";
        var word = window.CruciKeyboard ? window.CruciKeyboard.getWord() : "";
        var answers = board
          ? board.getAnswers()
          : { "1_across": word };
        submitProgress(puzzleId, word, answers);
      });
    }

    restoreSession().then(flushPending);
    loadPuzzles();
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", wire);
  } else {
    wire();
  }

  window.CruciApi = {
    request: request,
    login: login,
    register: register,
    restoreSession: restoreSession,
    currentUser: currentUser,
    currentRole: currentRole,
    listClassrooms: listClassrooms,
    createClassroom: createClassroom,
    joinClassroom: joinClassroom,
    getClassroom: getClassroom,
    updateClassroom: updateClassroom,
    listWordLists: listWordLists,
    listClassroomLists: listClassroomLists,
    assignClassroomLists: assignClassroomLists,
    unassignClassroomList: unassignClassroomList,
    listClassroomPuzzles: listClassroomPuzzles,
    getClassroomProgress: getClassroomProgress,
    getPractice: getPractice,
    savePractice: savePractice,
    checkAnswers: checkAnswers,
    listPacks: listPacks,
    getPackBlock: getPackBlock,
    checkPackMini: checkPackMini,
    submitProgress: submitProgress,
    loadPuzzles: loadPuzzles,
    flushQueue: flushQueue,
    flushPending: flushPending,
    logout: clearSession,
    token: getToken
  };
}());
