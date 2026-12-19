(function () {
  "use strict";

  function api() { return window.CruciApi; }
  function q(sel) { return document.querySelector(sel); }
  function esc(text) { return String(text == null ? "" : text); }
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text !== undefined && text !== null) n.textContent = String(text);
    return n;
  }

  var state = { users: [], codes: [], lists: [], busy: false };

  function setStatus(sel, msg) { var n = q(sel); if (n) n.textContent = msg || ""; }

  function renderMetrics(data) {
    var list = q("[data-admin-metrics]");
    if (!list) return;
    list.textContent = "";
    if (!data) return;
    var items = [
      ["Usuarios", data.total_users],
      ["Alumnos", data.students],
      ["Docentes", data.teachers],
      ["Admins", data.admins],
      ["Aulas", data.classrooms],
      ["Crucigramas", data.puzzles],
      ["Listas", data.word_lists],
      ["Crucigramas completados", data.puzzle_completions]
    ];
    items.forEach(function (it) {
      var li = el("li", "cw-classroom-card cw-progress-card");
      li.appendChild(el("h4", "cw-classroom-card__title", it[0]));
      li.appendChild(el("p", "cw-progress-card__value", String(it[1])));
      list.appendChild(li);
    });
  }

  function loadMetrics() {
    if (!api()) return Promise.resolve();
    return api().request("/api/admin/metrics").then(function (r) {
      renderMetrics(r.data);
    }).catch(function () {
      setStatus("[data-admin-code-result]", "");
    });
  }

  function renderUsers() {
    var list = q("[data-admin-users]");
    if (!list) return;
    list.textContent = "";
    if (!state.users.length) {
      list.appendChild(el("li", "cw-classroom-empty", "No hay usuarios para este filtro."));
      return;
    }
    state.users.forEach(function (u) {
      var li = el("li", "cw-classroom-card");
      li.appendChild(el("h4", "cw-classroom-card__title", u.username));
      li.appendChild(el("p", "cw-classroom-card__meta", "ROL: " + String(u.role || "").toUpperCase() + " · ID: " + u.id));
      var actions = el("div", "cw-classroom-actions");
      var edit = el("button", "cw-button cw-button--secondary", "EDITAR");
      edit.type = "button";
      edit.addEventListener("click", function () { startEditUser(u); });
      var del = el("button", "cw-button cw-button--secondary", "DAR DE BAJA");
      del.type = "button";
      del.addEventListener("click", function () { deleteUser(u); });
      actions.appendChild(edit);
      actions.appendChild(del);
      li.appendChild(actions);
      list.appendChild(li);
    });
  }

  function loadUsers() {
    if (!api()) return Promise.resolve();
    var role = (q("[data-admin-user-filter]") || {}).value || "";
    var path = "/api/admin/users" + (role ? "?role=" + encodeURIComponent(role) : "");
    return api().request(path).then(function (r) {
      state.users = Array.isArray(r.data) ? r.data : [];
      renderUsers();
      setStatus("[data-admin-users-status]", "Usuarios al día.");
    }).catch(function (err) {
      setStatus("[data-admin-users-status]", err && err.message ? err.message : "No se pudieron cargar los usuarios.");
    });
  }

  function startEditUser(u) {
    resetListForm();
    var form = q("[data-admin-user-form]");
    if (!form) return;
    form.elements.user_id.value = String(u.id);
    form.elements.username.value = u.username || "";
    form.elements.password.value = "";
    var role = String(u.role || "student").toLowerCase();
    form.elements.role.value = (role === "teacher" || role === "admin") ? role : "student";
    var cancel = q("[data-admin-user-cancel]");
    if (cancel) cancel.hidden = false;
    setStatus("[data-admin-users-status]", "Editando usuario #" + u.id + ". La contraseña queda igual si la dejas vacía.");
  }

  function resetUserForm() {
    var form = q("[data-admin-user-form]");
    if (!form) return;
    form.reset();
    form.elements.user_id.value = "";
    form.elements.role.value = "student";
    var cancel = q("[data-admin-user-cancel]");
    if (cancel) cancel.hidden = true;
  }

  function saveUser(event) {
    event.preventDefault();
    if (!api()) return;
    var form = q("[data-admin-user-form]");
    var id = form.elements.user_id.value;
    var roleValue = String(form.elements.role.value || "student").toLowerCase();
    if (roleValue !== "student" && roleValue !== "teacher" && roleValue !== "admin") {
      roleValue = "student";
    }
    var payload = {
      username: form.elements.username.value.trim(),
      role: roleValue
    };
    var pass = form.elements.password.value;
    var req;
    if (id) {
      if (pass) payload.password = pass;
      req = api().request("/api/admin/users/" + id, { method: "PATCH", body: payload });
    } else {
      if (!pass || pass.length < 6) {
        setStatus("[data-admin-users-status]", "La contraseña necesita al menos 6 caracteres.");
        return;
      }
      payload.password = pass;
      req = api().request("/api/admin/users", { method: "POST", body: payload });
    }
    req.then(function () {
      resetUserForm();
      setStatus("[data-admin-users-status]", "Usuario guardado.");
      return loadUsers();
    }).catch(function (err) {
      setStatus("[data-admin-users-status]", err && err.message ? err.message : "No se pudo guardar el usuario.");
    });
  }

  function deleteUser(u) {
    if (!api()) return;
    var ok = window.confirm("Vas a dar de baja la cuenta de " + u.username + ". ?Continuar?");
    if (!ok) return;
    api().request("/api/admin/users/" + u.id, { method: "DELETE" }).then(function () {
      setStatus("[data-admin-users-status]", "Usuario dado de baja.");
      return loadUsers();
    }).catch(function (err) {
      setStatus("[data-admin-users-status]", err && err.message ? err.message : "No se pudo dar de baja al usuario.");
    });
  }

  function renderCodes() {
    var list = q("[data-admin-codes]");
    if (!list) return;
    list.textContent = "";
    if (!state.codes.length) {
      list.appendChild(el("li", "cw-classroom-empty", "No hay códigos generados todavía."));
      return;
    }
    state.codes.forEach(function (c) {
      var li = el("li", "cw-classroom-card");
      li.appendChild(el("h4", "cw-classroom-card__title", c.code));
      li.appendChild(el("p", "cw-classroom-card__meta", "ESTADO: " + String(c.status || "").toUpperCase()));
      var actions = el("div", "cw-classroom-actions");
      var copy = el("button", "cw-button cw-button--secondary", "COPIAR");
      copy.type = "button";
      copy.addEventListener("click", function () { copyCode(c.code); });
      actions.appendChild(copy);
      if (c.status === "available") {
        var revoke = el("button", "cw-button cw-button--secondary", "REVOCAR");
        revoke.type = "button";
        revoke.addEventListener("click", function () { revokeCode(c.id); });
        actions.appendChild(revoke);
      }
      li.appendChild(actions);
      list.appendChild(li);
    });
  }

  function copyCode(code) {
    var msg = q("[data-admin-code-result]");
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(code).then(function () {
        if (msg) msg.textContent = "Código copiado: " + code;
      }).catch(function () {
        if (msg) msg.textContent = "Código: " + code + " (c? pialo manualmente).";
      });
      return;
    }
    if (msg) msg.textContent = "Código: " + code + " (c? pialo manualmente).";
  }

  function loadCodes() {
    if (!api()) return Promise.resolve();
    return api().request("/api/admin/teacher-codes").then(function (r) {
      state.codes = Array.isArray(r.data) ? r.data : [];
      renderCodes();
    }).catch(function (err) {
      setStatus("[data-admin-code-result]", err && err.message ? err.message : "No se pudieron cargar los códigos.");
    });
  }

  function generateCode() {
    if (!api()) return;
    setStatus("[data-admin-code-result]", "Generando código...");
    api().request("/api/admin/teacher-codes", { method: "POST", body: {} }).then(function (r) {
      var code = r.data && r.data.code ? r.data.code : "";
      setStatus("[data-admin-code-result]", code ? "Código generado: " + code : "Código generado.");
      return loadCodes();
    }).catch(function (err) {
      var msg = err && err.message ? err.message : "No se pudo generar el código.";
      if (err && err.status) { msg = msg + " (HTTP " + err.status + ")."; }
      if (err && err.status === 500) { msg = msg + " Revisa que la base de datos tenga aplicada la migración más reciente (alembic upgrade head)."; }
      setStatus("[data-admin-code-result]", msg);
    });
  }

  function revokeCode(id) {
    if (!api()) return;
    var ok = window.confirm("Vas a revocar este código. ?Continuar?");
    if (!ok) return;
    api().request("/api/admin/teacher-codes/" + id + "/revoke", { method: "POST" }).then(function () {
      setStatus("[data-admin-code-result]", "Código revocado.");
      return loadCodes();
    }).catch(function (err) {
      setStatus("[data-admin-code-result]", err && err.message ? err.message : "No se pudo revocar el código.");
    });
  }

  function wordsToText(words) {
    var items = Array.isArray(words) ? words : [];
    return items.map(function (w) {
      var word = String((w && w.word) || "").trim().toUpperCase();
      var tr = String((w && w.translation) || "").trim();
      var definitionEn = String((w && w.definition_en) || "").trim();
      var hint = String((w && (w.synonym_hint != null ? w.synonym_hint : w.hint)) || "").trim();
      var example = String((w && w.example) || "").trim();
      if (!word) return "";
      var fields = [word, tr, definitionEn, hint, example];
      var sep = fields.join(" ").indexOf(",") >= 0 ? " | " : ", ";
      return fields.join(sep);
    }).filter(Boolean).join("\n");
  }

  function splitWordLine(line) {
    if (line.indexOf("|") >= 0) return { parts: line.split("|"), sep: "|" };
    if (line.indexOf("\t") >= 0) return { parts: line.split("\t"), sep: "\t" };
    if (line.indexOf(",") >= 0) return { parts: line.split(","), sep: "," };
    return { parts: line.split(":"), sep: ":" };
  }

  function parseWordsText(text, listName) {
    var raw = String(text || "").replace(/\r\n?/g, "\n");
    var lines = raw.split(/\n|;/).map(function (l) { return l.trim(); }).filter(Boolean);
    var out = [];
    var seen = {};
    var errors = [];
    lines.forEach(function (line, idx) {
      var split = splitWordLine(line);
      var parts = split.parts.map(function (p) { return String(p || "").trim(); });
      if (parts.length < 5) {
        errors.push("L?nea " + (idx + 1) + ": faltan columnas. Formato esperado (5): PALABRA, traducci?n, definici?n_en, pista/sin?nimo, ejemplo.");
        return;
      }
      var word = String(parts[0] || "").trim().toUpperCase();
      var translation = String(parts[1] || "").trim();
      var definitionEn = String(parts[2] || "").trim();
      var synonymHint = String(parts[3] || "").trim();
      var example = String((split.sep === "," ? parts.slice(4).join(",") : parts.slice(4).join(split.sep)) || "").trim();
      if (split.sep !== "," && parts.length > 5) {
        errors.push("L?nea " + (idx + 1) + ": sobran columnas. Usa exactamente 5: PALABRA, traducci?n, definici?n_en, pista/sin?nimo, ejemplo.");
        return;
      }
      if (!word) { return; }
      if (!/^[A-Z]{2,15}$/.test(word)) {
        errors.push("L?nea " + (idx + 1) + ": \"" + word + "\" no es v?lido. Usa 2 a 15 letras A-Z (sin espacios ni acentos).");
        return;
      }
      if (!translation) {
        errors.push("L?nea " + (idx + 1) + ": falta la traducci?n para " + word + ".");
        return;
      }
      if (!definitionEn) {
        errors.push("L?nea " + (idx + 1) + ": falta la definici?n en ingl?s para " + word + " (columna 3).");
        return;
      }
      var key = word;
      if (seen[key]) { return; }
      seen[key] = true;
      out.push({
        word: word,
        translation: translation,
        level: "A1",
        theme: (String(listName || "").trim() || "General").slice(0, 60),
        definition_en: definitionEn,
        synonym_hint: synonymHint || null,
        example: example || null,
        is_power: false
      });
    });
    return { words: out, errors: errors };
  }

  function renderLists() {
    var list = q("[data-admin-lists]");
    if (!list) return;
    list.textContent = "";
    if (!state.lists.length) {
      list.appendChild(el("li", "cw-classroom-empty", "No hay listas globales todavía."));
      return;
    }
    state.lists.forEach(function (item) {
      var li = el("li", "cw-classroom-card");
      li.appendChild(el("h4", "cw-classroom-card__title", item.name));
      if (item.description) li.appendChild(el("p", "cw-classroom-card__copy", item.description));
      li.appendChild(el("p", "cw-classroom-card__meta", "PALABRAS: " + Number(item.word_count || (item.words || []).length || 0)));
      var actions = el("div", "cw-classroom-actions");
      var edit = el("button", "cw-button cw-button--secondary", "EDITAR");
      edit.type = "button";
      edit.addEventListener("click", function () { startEditList(item); });
      var del = el("button", "cw-button cw-button--secondary", "DAR DE BAJA");
      del.type = "button";
      del.addEventListener("click", function () { deleteList(item); });
      actions.appendChild(edit);
      actions.appendChild(del);
      li.appendChild(actions);
      list.appendChild(li);
    });
  }

  function loadLists() {
    if (!api()) return Promise.resolve();
    return api().request("/api/admin/word-lists").then(function (r) {
      state.lists = Array.isArray(r.data) ? r.data : [];
      renderLists();
      setStatus("[data-admin-lists-status]", "Listas al día.");
    }).catch(function (err) {
      setStatus("[data-admin-lists-status]", err && err.message ? err.message : "No se pudieron cargar las listas.");
    });
  }

  function startEditList(item) {
    var form = q("[data-admin-list-form]");
    if (!form) return;
    resetListForm();
    form.elements.list_id.value = String(item.id);
    form.elements.name.value = item.name || "";
    form.elements.description.value = item.description || "";
    var wordsField = form.elements.words_text;
    if (wordsField) {
      var localWords = Array.isArray(item.words) ? item.words : null;
      if (localWords) {
        wordsField.value = wordsToText(localWords);
      } else {
        wordsField.value = "";
        wordsField.placeholder = "Cargando palabras...";
        api().request("/api/admin/word-lists/" + item.id).then(function (r) {
          var detail = r.data || {};
          if (form.elements.list_id.value === String(item.id)) {
            wordsField.value = wordsToText(detail.words || []);
            wordsField.placeholder = "Ejemplo (5 columnas):\nAPPLE, manzana, a red fruit, red fruit, I eat an apple every day.\nHOUSE, casa, a place to live, home, My house is big.";
          }
        }).catch(function () {
          if (form.elements.list_id.value === String(item.id)) {
            wordsField.value = "";
            wordsField.placeholder = "Ejemplo (5 columnas):\nAPPLE, manzana, a red fruit, red fruit, I eat an apple every day.\nHOUSE, casa, a place to live, home, My house is big.";
            setStatus("[data-admin-lists-status]", "No se pudieron cargar las palabras de la lista. Puedes escribirlas de nuevo.");
          }
        });
      }
    }
    var cancel = q("[data-admin-list-cancel]");
    if (cancel) cancel.hidden = false;
    setStatus("[data-admin-lists-status]", "Editando lista #" + item.id + ". Guarda para aplicar los cambios.");
  }

  function resetListForm() {
    var form = q("[data-admin-list-form]");
    if (!form) return;
    form.reset();
    form.elements.list_id.value = "";
    if (form.elements.words_text) form.elements.words_text.value = "";
    var cancel = q("[data-admin-list-cancel]");
    if (cancel) cancel.hidden = true;
  }

  function saveList(event) {
    event.preventDefault();
    if (!api()) return;
    var form = q("[data-admin-list-form]");
    var id = form.elements.list_id.value;
    var name = form.elements.name.value.trim();
    var parsed = parseWordsText(form.elements.words_text ? form.elements.words_text.value : "", name);
    if (parsed.errors.length) {
      setStatus("[data-admin-lists-status]", parsed.errors[0]);
      return;
    }
    if (!id && !parsed.words.length) {
      setStatus("[data-admin-lists-status]", "Agrega al menos una palabra (5 columnas: PALABRA, traducción, definición_en, pista/sinónimo, ejemplo).");
      return;
    }
    var payload = {
      name: name,
      description: form.elements.description.value.trim() || null
    };
    if (parsed.words.length) {
      payload.words = parsed.words;
      payload.word_ids = [];
    } else if (!id) {
      payload.words = [];
      payload.word_ids = [];
    }
    var req = id
      ? api().request("/api/admin/word-lists/" + id, { method: "PATCH", body: payload })
      : api().request("/api/admin/word-lists", { method: "POST", body: payload });
    req.then(function () {
      resetListForm();
      setStatus("[data-admin-lists-status]", "Lista guardada.");
      return loadLists();
    }).catch(function (err) {
      setStatus("[data-admin-lists-status]", err && err.message ? err.message : "No se pudo guardar la lista.");
    });
  }

  function deleteList(item) {
    if (!api()) return;
    var ok = window.confirm("Vas a dar de baja la lista \"" + item.name + "\". ?Continuar?");
    if (!ok) return;
    api().request("/api/admin/word-lists/" + item.id, { method: "DELETE" }).then(function () {
      setStatus("[data-admin-lists-status]", "Lista dada de baja.");
      return loadLists();
    }).catch(function (err) {
      setStatus("[data-admin-lists-status]", err && err.message ? err.message : "No se pudo dar de baja la lista.");
    });
  }

  function refreshAll() {
    loadMetrics();
    loadUsers();
    loadCodes();
    loadLists();
  }

  function applyVisibility(user) {
    var panel = q("[data-admin-panel]");
    if (!panel) return;
    var isAdmin = !!(user && String(user.role).toLowerCase() === "admin");
    panel.hidden = !isAdmin;
    if (isAdmin) {
      refreshAll();
    }
  }

  function wire() {
    var userForm = q("[data-admin-user-form]");
    if (userForm) userForm.addEventListener("submit", saveUser);
    var userCancel = q("[data-admin-user-cancel]");
    if (userCancel) userCancel.addEventListener("click", function () { resetUserForm(); setStatus("[data-admin-users-status]", ""); });
    var refreshUsers = q("[data-admin-refresh-users]");
    if (refreshUsers) refreshUsers.addEventListener("click", loadUsers);
    var filter = q("[data-admin-user-filter]");
    if (filter) filter.addEventListener("change", loadUsers);

    var gen = q("[data-admin-generate-code]");
    if (gen) gen.addEventListener("click", generateCode);
    var refCodes = q("[data-admin-refresh-codes]");
    if (refCodes) refCodes.addEventListener("click", loadCodes);

    var listForm = q("[data-admin-list-form]");
    if (listForm) listForm.addEventListener("submit", saveList);
    var listCancel = q("[data-admin-list-cancel]");
    if (listCancel) listCancel.addEventListener("click", function () { resetListForm(); setStatus("[data-admin-lists-status]", ""); });
    var refLists = q("[data-admin-refresh-lists]");
    if (refLists) refLists.addEventListener("click", loadLists);
    var refMetrics = q("[data-admin-refresh-metrics]");
    if (refMetrics) refMetrics.addEventListener("click", loadMetrics);

    document.addEventListener("cruciword:authchange", function (event) {
      applyVisibility(event.detail ? event.detail.user : null);
    });
    var current = api() && typeof api().currentUser === "function" ? api().currentUser() : null;
    applyVisibility(current);
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", wire);
  } else {
    wire();
  }
})();
