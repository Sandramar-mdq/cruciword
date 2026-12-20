(function () {
  "use strict";

  var state = {
    user: null,
    role: null,
    list: [],
    detail: null,
    assigned: [],
    catalog: [],
    progress: null,
    busy: false
  };

  function api() {
    return window.CruciApi;
  }

  function store() {
    return window.CruciStorage;
  }

  function query(selector) {
    return document.querySelector(selector);
  }

  function isTeacher(role) {
    return role === "teacher";
  }

  function isStudent(role) {
    return role === "student";
  }

  function isAdmin(role) {
    return role === "admin";
  }

  function listKey() {
    return state.role === "student" ? "student" : "teacher";
  }

  function feedback(message) {
    var node = query("[data-classroom-status]");
    if (node) {
      node.textContent = message;
    }
  }

  function listFormStatus(message) {
    var node = query("[data-list-form-status]");
    if (node) {
      node.textContent = message || "";
    }
    feedback(message || "");
  }

  function element(tag, className, text) {
    var node = document.createElement(tag);
    if (className) {
      node.className = className;
    }
    if (text !== undefined && text !== null) {
      node.textContent = String(text);
    }
    return node;
  }

  function actionButton(label, action, id, secondary) {
    var button = element(
      "button",
      secondary ? "cw-button cw-button--secondary" : "cw-button",
      label
    );
    button.type = "button";
    button.setAttribute("data-classroom-action", action);
    button.setAttribute("data-classroom-id", String(id));
    return button;
  }

  function listButton(label, action, classroomId, listId, secondary) {
    var button = element(
      "button",
      secondary ? "cw-button cw-button--secondary" : "cw-button",
      label
    );
    button.type = "button";
    button.setAttribute("data-list-action", action);
    button.setAttribute("data-classroom-id", String(classroomId));
    button.setAttribute("data-list-id", String(listId));
    return button;
  }

  function setBusy(busy) {
    state.busy = busy;
    var forms = document.querySelectorAll(
      "[data-classroom-create], [data-classroom-join], [data-classroom-edit], [data-list-assign], [data-classroom-progress]"
    );
    Array.prototype.forEach.call(forms, function (form) {
      Array.prototype.forEach.call(form.querySelectorAll("button, input, select, textarea"), function (
        control
      ) {
        control.disabled = busy;
      });
    });
  }

  function setListFormBusy(busy) {
    var form = query("[data-list-form]");
    if (!form) {
      return;
    }
    Array.prototype.forEach.call(form.querySelectorAll("button, input, textarea"), function (
      control
    ) {
      control.disabled = busy;
    });
  }

  function renderList(classrooms) {
    var list = query("[data-classroom-list]");
    if (!list) {
      return;
    }
    var items = Array.isArray(classrooms) ? classrooms : [];
    state.list = items;
    notifySession();
    list.textContent = "";

    if (!items.length) {
      var empty = element(
        "li",
        "cw-classroom-empty",
        isTeacher(state.role)
          ? "Todavía no hay aulas aquí. Crea una y comparte el código cuando quieras."
          : "Todavía no hay aulas aquí. Entra con el código que te dio tu docente."
      );
      list.appendChild(empty);
      return;
    }

    items.forEach(function (classroom) {
      var item = element("li", "cw-classroom-card");
      item.setAttribute("data-classroom-id", String(classroom.id));
      item.appendChild(element("h3", "cw-classroom-card__title", classroom.name));
      if (classroom.description) {
        item.appendChild(element("p", "cw-classroom-card__copy", classroom.description));
      }
      item.appendChild(
        element(
          "p",
          "cw-classroom-code",
          "CÓDIGO " + String(classroom.join_code || "").toUpperCase()
        )
      );
      var meta = "ESTUDIANTES: " + Number(classroom.student_count || 0);
      if (classroom.status === "archived") {
        meta += " · ARCHIVADA";
      }
      item.appendChild(
        element(
          "p",
          "cw-classroom-card__meta" +
            (classroom.status === "archived" ? " cw-classroom-status--archived" : ""),
          meta
        )
      );

      var actions = element("div", "cw-classroom-actions");
      actions.appendChild(actionButton("VER DETALLE", "detail", classroom.id, true));
      if (isTeacher(state.role)) {
        actions.appendChild(actionButton("EDITAR", "edit", classroom.id, true));
        actions.appendChild(
          actionButton(
            classroom.status === "archived" ? "ACTIVAR" : "ARCHIVAR",
            "archive",
            classroom.id,
            true
          )
        );
        actions.appendChild(actionButton("NUEVO CÓDIGO", "regenerate", classroom.id, true));
      }
      if (isStudent(state.role)) {
        actions.appendChild(actionButton("SALIR DEL AULA", "leave", classroom.id, true));
      }
      item.appendChild(actions);
      list.appendChild(item);
    });
  }

  function renderDetail(classroom) {
    var detail = query("[data-classroom-detail]");
    if (!detail || !classroom) {
      return;
    }
    detail.hidden = false;
    state.detail = classroom;
    notifySession();
    var listSection = query("[data-classroom-lists]");
    if (listSection) {
      listSection.hidden = false;
    }
    var title = query("[data-detail-title]");
    var meta = query("[data-detail-meta]");
    var students = query("[data-detail-students]");
    if (title) {
      title.textContent = classroom.name;
    }
    if (meta) {
      meta.textContent =
        "CÓDIGO " +
        String(classroom.join_code || "").toUpperCase() +
        " · " +
        Number(classroom.student_count || 0) +
        " ESTUDIANTES" +
        (classroom.status === "archived" ? " · ARCHIVADA" : "");
    }
    if (students) {
      students.textContent = "";
      var people = Array.isArray(classroom.students) ? classroom.students : [];
      if (!people.length) {
        students.appendChild(element("li", "cw-classroom-empty", "Sin estudiantes vinculados."));
      } else {
        people.forEach(function (student) {
          var row = element("li", "cw-classroom-student cw-classroom-student--row");
          row.appendChild(element("span", "cw-classroom-student__name", student.username));
          if (isTeacher(state.role) && classroom && classroom.id) {
            var remove = element("button", "cw-button cw-button--secondary cw-classroom-student__remove", "DAR DE BAJA");
            remove.type = "button";
            remove.setAttribute("data-student-action", "remove");
            remove.setAttribute("data-classroom-id", String(classroom.id));
            remove.setAttribute("data-student-id", String(student.id));
            row.appendChild(remove);
          }
          students.appendChild(row);
        });
      }
    }
  }


  function parseListWords(text, listName) {
    var lines = String(text || "").split(/\r?\n/);
    var words = [];
    for (var i = 0; i < lines.length; i += 1) {
      var raw = lines[i].trim();
      if (!raw) {
        continue;
      }
      var parts = raw.split("|").map(function (part) { return part.trim(); });
      if (parts.length !== 5) {
        return {
          error: raw.indexOf("|") === -1 && raw.indexOf(",") !== -1
            ? "Usa | como separador de 5 columnas. Las comas pueden ir dentro de la definición o el ejemplo."
            : "Cada línea debe tener 5 columnas separadas por |: palabra | traducción | definición en inglés | pista | ejemplo."
        };
      }
      var word = {
        word: (parts[0] || "").toUpperCase(),
        translation: parts[1] || "",
        level: "A1",
        theme: (String(listName || "").trim() || "General").slice(0, 60),
        definition_en: parts[2] || "",
        synonym_hint: parts[3] || "",
        example: parts[4] || "",
        is_power: false
      };
      if (!/^[A-Z]{2,15}$/.test(word.word)) {
        return { error: "Cada palabra debe tener entre 2 y 15 letras A-Z, sin acentos ni espacios." };
      }
      if (!word.translation || !word.definition_en) {
        return { error: "Faltan datos en una línea (palabra, traducción o definición en inglés)." };
      }
      if (
        word.translation.length > 160 ||
        word.definition_en.length > 1000 ||
        (word.synonym_hint && word.synonym_hint.length > 120) ||
        (word.example && word.example.length > 500)
      ) {
        return { error: "Una línea supera el máximo de caracteres permitido." };
      }
      words.push(word);
    }
    if (!words.length) {
      return { error: "Agrega al menos una palabra." };
    }
    return { words: words };
  }

  function wordsToText(words) {
    var items = Array.isArray(words) ? words : [];
    return items.map(function (item) {
      return [item.word || "", item.translation || "", item.definition_en || "", item.synonym_hint || item.hint || "", item.example || ""].join(" | ");
    }).join("\n");
  }

  function resetListForm() {
    var form = query("[data-list-form]");
    if (!form) {
      return;
    }
    form.reset();
    if (form.elements.list_id) {
      form.elements.list_id.value = "";
    }
    var title = query("[data-list-form-title]");
    if (title) {
      title.textContent = "DATOS DE LA LISTA";
    }
    var cancel = query("[data-list-cancel]");
    if (cancel) {
      cancel.hidden = true;
    }
  }

  function rememberSavedList(classroomId, saved, isEdit) {
    if (!saved) {
      return;
    }
    var entry = Object.assign({}, saved, {
      word_count: Array.isArray(saved.words) ? saved.words.length : 0
    });
    var catalog = (state.catalog || []).slice();
    var catalogIndex = -1;
    for (var i = 0; i < catalog.length; i += 1) {
      if (String(catalog[i].id) === String(entry.id)) {
        catalogIndex = i;
        break;
      }
    }
    if (catalogIndex >= 0) {
      catalog[catalogIndex] = entry;
    } else {
      catalog.push(entry);
    }
    var assigned = (state.assigned || []).slice();
    var assignedIndex = -1;
    for (var j = 0; j < assigned.length; j += 1) {
      if (String(assigned[j].id) === String(entry.id)) {
        assignedIndex = j;
        break;
      }
    }
    if (assignedIndex >= 0) {
      assigned[assignedIndex] = entry;
    } else if (!isEdit) {
      assigned.push(entry);
    }
    state.catalog = catalog;
    state.assigned = assigned;
    if (store()) {
      store().saveWordListCatalog(catalog);
      store().saveClassroomWordLists(classroomId, assigned);
    }
  }

  function startEditList(classroomId, listId) {
    if (!isTeacher(state.role)) {
      return;
    }
    var item = (state.catalog || []).concat(state.assigned || []).filter(function (candidate) {
      return String(candidate.id) === String(listId);
    })[0];
    if (!item) {
      return;
    }
    var form = query("[data-list-form]");
    if (!form) {
      return;
    }
    form.hidden = false;
    form.elements.list_id.value = String(item.id);
    form.elements.name.value = item.name || "";
    form.elements.description.value = item.description || "";
    form.elements.words.value = wordsToText(item.words || []);
    var title = query("[data-list-form-title]");
    if (title) {
      title.textContent = "EDITAR LISTA DEL AULA";
    }
    var cancel = query("[data-list-cancel]");
    if (cancel) {
      cancel.hidden = false;
    }
    if (typeof form.scrollIntoView === "function") {
      form.scrollIntoView({ block: "nearest" });
    }
  }
  function renderWordLists(classroomId, assigned, catalog) {
    var container = query("[data-classroom-lists]");
    var assignedNode = query("[data-detail-lists]");
    if (!container || !assignedNode) {
      return;
    }
    var items = Array.isArray(assigned) ? assigned : [];
    var options = Array.isArray(catalog) ? catalog : [];
    state.assigned = items;
    state.catalog = options;
    container.hidden = false;
    assignedNode.textContent = "";
    var listFormNode = query("[data-list-form]");
    if (listFormNode) {
      listFormNode.hidden = !isTeacher(state.role);
    }
    var createSection = query("[data-list-create-section]");
    if (createSection) {
      createSection.hidden = !isTeacher(state.role);
    }

    if (!items.length) {
      assignedNode.appendChild(
        element(
          "li",
          "cw-classroom-empty",
          isTeacher(state.role)
            ? "Todavía no asignas listas a esta aula."
            : "Tu docente todavía no asigna listas aquí."
        )
      );
    } else {
      items.forEach(function (item) {
        var card = element("li", "cw-classroom-card cw-classroom-list-card");
        card.setAttribute("data-assigned-list-id", String(item.id));
        card.appendChild(element("h3", "cw-classroom-card__title", item.name));
        if (item.description) {
          card.appendChild(element("p", "cw-classroom-card__copy", item.description));
        }
        card.appendChild(
          element(
            "p",
            "cw-classroom-card__meta",
            "PALABRAS: " + Number(item.word_count || 0)
          )
        );
        if (!isTeacher(state.role)) {
          card.appendChild(
            element("p", "cw-list-progress", listProgressText(classroomId))
          );
        }
        var assignedActions = element("div", "cw-classroom-actions");
        assignedActions.appendChild(
          listButton("PRACTICAR CRUCIGRAMA", "practice", classroomId, item.id)
        );
        if (isTeacher(state.role)) {
          assignedActions.appendChild(
            listButton("EDITAR", "edit-list", classroomId, item.id, true)
          );
          assignedActions.appendChild(
            listButton("QUITAR", "unassign", classroomId, item.id, true)
          );
        }
        card.appendChild(assignedActions);
        assignedNode.appendChild(card);
      });
    }

    var assignPanel = query("[data-list-assign]");
    var optionsNode = query("[data-list-options]");
    if (!assignPanel || !optionsNode) {
      return;
    }
    assignPanel.hidden = !isTeacher(state.role);
    if (!isTeacher(state.role)) {
      return;
    }
    optionsNode.textContent = "";
    var assignedIds = {};
    items.forEach(function (item) {
      assignedIds[String(item.id)] = true;
    });
    var available = options.filter(function (item) {
      return !assignedIds[String(item.id)];
    });
    if (!available.length) {
      optionsNode.appendChild(
        element(
          "div",
          "cw-classroom-empty",
          options.length
            ? "Todas tus listas ya están en esta aula."
            : "Crea una lista de vocabulario para asignarla aquí."
        )
      );
      return;
    }
    available.forEach(function (item) {
      var option = element("div", "cw-classroom-card cw-classroom-option");
      option.appendChild(element("h3", "cw-classroom-card__title", item.name));
      if (item.description) {
        option.appendChild(element("p", "cw-classroom-card__copy", item.description));
      }
      option.appendChild(
        element(
          "p",
          "cw-classroom-card__meta",
          "PALABRAS: " + Number(item.word_count || 0)
        )
      );
      var optionActions = element("div", "cw-classroom-actions");
      optionActions.appendChild(listButton("ASIGNAR", "assign", classroomId, item.id));
      option.appendChild(optionActions);
      optionsNode.appendChild(option);
    });
  }


  function handleListFormSubmit(event) {
    event.preventDefault();
    if (!api() || !isTeacher(state.role) || !state.detail) {
      listFormStatus("Inicia sesión como docente para guardar listas.");
      return;
    }
    var form = query("[data-list-form]");
    if (!form) {
      return;
    }
    var classroomId = state.detail.id;
    var name = form.elements.name.value.trim();
    var description = form.elements.description.value.trim();
    var parsed = parseListWords(form.elements.words.value, name);
    if (!name) {
      listFormStatus("Escribe un nombre para la lista.");
      return;
    }
    if (parsed.error) {
      listFormStatus(parsed.error);
      return;
    }
    var payload = {
      name: name,
      description: description || null,
      words: parsed.words
    };
    var listId = parseInt(form.elements.list_id.value, 10);
    var isEdit = isFinite(listId) && listId > 0;
    var path = isEdit
      ? "/api/classrooms/" + classroomId + "/word-lists/" + listId
      : "/api/classrooms/" + classroomId + "/word-lists";
    var method = isEdit ? "PATCH" : "POST";
    var queuedMessage = "Lista guardada aquí. Se enviará al volver la conexión.";

    setListFormBusy(true);
    listFormStatus("Guardando lista...");
    var action;
    if (!navigator.onLine) {
      action = Promise.resolve(null);
    } else if (isEdit) {
      action = api().updateClassroomWordList(classroomId, listId, payload);
    } else {
      action = api().createClassroomWordList(classroomId, payload);
    }
    return action
      .then(function (saved) {
        if (!navigator.onLine) {
          return queueMutation(path, method, payload, queuedMessage).then(function () {
            listFormStatus(queuedMessage);
            return null;
          });
        }
        if (!saved) {
          throw new Error("No se pudo guardar la lista. Revisa los datos del aula.");
        }
        rememberSavedList(classroomId, saved, isEdit);
        var message = isEdit
          ? "Lista actualizada. El aula ya usa la versión nueva."
          : "Lista creada. Ya está asignada a esta aula.";
        resetListForm();
        listFormStatus(message);
        return refreshClassroomExtras(classroomId).then(function () {
          listFormStatus(message);
          return null;
        });
      })
      .catch(function (error) {
        if (isOfflineError(error) && navigator.onLine) {
          return queueMutation(path, method, payload, queuedMessage).then(function () {
            listFormStatus(queuedMessage);
            return null;
          });
        }
        listFormStatus(error && error.message ? error.message : "No se pudo guardar la lista.");
        return null;
      })
      .then(function (result) {
        setListFormBusy(false);
        return result;
      });
  }

  function progressStatus(message) {
    var node = query("[data-group-progress-status]");
    if (node) {
      node.textContent = message;
    }
  }

  function formatProgressDate(value) {
    if (!value) {
      return "SIN ACTIVIDAD";
    }
    var date = new Date(value);
    if (isNaN(date.getTime())) {
      return "SIN ACTIVIDAD";
    }
    return date.toLocaleString("es", { dateStyle: "short", timeStyle: "short" });
  }

  function localProgressSummary(classroomId) {
    var puzzles = store() ? store().getClassroomPuzzles(classroomId) : [];
    var completed = 0;
    var pending = 0;
    puzzles.forEach(function (puzzle) {
      var simple = store() ? store().getPuzzleProgress(puzzle.id) : {};
      var sync = window.CruciProgressSync;
      var entry = sync && typeof sync.getEntry === "function" ? sync.getEntry(puzzle.id) : null;
      var answers = simple.answers && typeof simple.answers === "object"
        ? Object.keys(simple.answers).length
        : 0;
      var hasPractice = answers > 0 || simple.bestScore !== undefined || !!(entry && entry.completedAt);
      var synced = simple.synced === true || !!(entry && (entry.synced === true || entry.syncState === "synced"));
      if (hasPractice && synced) {
        completed += 1;
      } else if (hasPractice) {
        pending += 1;
      }
    });
    return { total: puzzles.length, completed: completed, pending: pending };
  }

  function listProgressText(classroomId) {
    var summary = localProgressSummary(classroomId);
    if (!summary.total) {
      return "TU AVANCE EN EL AULA: SIN CRUCIGRAMAS PUBLICADOS";
    }
    var stateLabel = summary.pending
      ? "PENDIENTE DE ENVÍO"
      : summary.completed
        ? "AL DÍA"
        : "SIN PRÁCTICA AÚN";
    return (
      "TU AVANCE EN EL AULA: " +
      summary.completed +
      "/" +
      summary.total +
      " · " +
      stateLabel
    );
  }

  function renderGroupProgress(snapshot, cached) {
    var container = query("[data-classroom-progress]");
    var list = query("[data-group-progress-summary]");
    if (!container || !list) {
      return;
    }
    container.hidden = !isTeacher(state.role);
    if (!isTeacher(state.role)) {
      return;
    }
    state.progress = snapshot || null;
    list.textContent = "";
    if (!snapshot || !snapshot.classroom_id) {
      list.appendChild(
        element(
          "li",
          "cw-classroom-empty",
          "Todavía no hay un resumen guardado. Pulsa ACTUALIZAR PROGRESO cuando quieras."
        )
      );
      progressStatus("");
      return;
    }

    var enrolled = Number(snapshot.students_enrolled || 0);
    var withProgress = Number(snapshot.students_with_progress || 0);
    var available = Number(snapshot.puzzles_available || 0);
    var completed = Number(snapshot.puzzles_completed || 0);
    var percent = Math.max(0, Math.min(100, Number(snapshot.completion_percent || 0)));
    var cards = [
      { label: "ESTUDIANTES", value: String(enrolled) },
      { label: "CON PRÁCTICA GUARDADA", value: String(withProgress) },
      {
        label: "CRUCIGRAMAS TERMINADOS",
        value: completed + " DE " + enrolled * available
      },
      { label: "AVANCE GENERAL", value: percent + "%", bar: percent },
      {
        label: "LISTAS DEL AULA",
        value: String(Number(snapshot.word_lists_assigned || 0))
      },
      {
        label: "REPASOS TERMINADOS",
        value: String(Number(snapshot.retention_completed || 0))
      },
      { label: "ÚLTIMA ACTIVIDAD", value: formatProgressDate(snapshot.last_activity_at) }
    ];

    cards.forEach(function (card) {
      var item = element("li", "cw-classroom-card cw-progress-card");
      item.appendChild(element("h3", "cw-classroom-card__title", card.label));
      item.appendChild(element("p", "cw-progress-card__value", card.value));
      if (card.bar !== undefined) {
        var track = element("div", "cw-progress-track");
        track.setAttribute("role", "progressbar");
        track.setAttribute("aria-label", "Avance general del aula");
        track.setAttribute("aria-valuemin", "0");
        track.setAttribute("aria-valuemax", "100");
        track.setAttribute("aria-valuenow", String(card.bar));
        var fill = element("div", "cw-progress-fill");
        fill.style.width = String(card.bar) + "%";
        track.appendChild(fill);
        item.appendChild(track);
      }
      list.appendChild(item);
    });

    progressStatus(
      cached
        ? "Resumen guardado aquí del " + formatProgressDate(snapshot.fetchedAt)
        : "Resumen sin comparaciones individuales. Datos al día."
    );
  }

  function refreshGroupProgress(classroomId) {
    var id = parseInt(classroomId, 10);
    if (!isFinite(id) || id <= 0 || !isTeacher(state.role)) {
      return Promise.resolve(null);
    }
    var cached = store() ? store().getClassroomProgress(id) : null;
    renderGroupProgress(cached, true);
    if (!api()) {
      return Promise.resolve(cached);
    }
    if (!navigator.onLine) {
      progressStatus("Sin conexión: muestra el progreso guardado aquí.");
      return Promise.resolve(cached);
    }
    setBusy(true);
    return api()
      .getClassroomProgress(id)
      .then(function (snapshot) {
        var stored = Object.assign({}, snapshot || {}, {
          fetchedAt: new Date().toISOString()
        });
        if (store() && snapshot) {
          store().saveClassroomProgress(id, stored);
        }
        renderGroupProgress(stored, false);
        return stored;
      })
      .catch(function (error) {
        renderGroupProgress(cached, true);
        progressStatus(
          error && error.status === 404
            ? "Ya no tienes acceso al progreso de esta aula."
            : "Sin conexión: muestra el progreso guardado aquí."
        );
        return cached;
      })
      .then(function (result) {
        setBusy(false);
        return result;
      });
  }

  function refreshClassroomExtras(classroomId) {
    var tasks = [refreshLists(classroomId)];
    if (isTeacher(state.role)) {
      tasks.push(refreshGroupProgress(classroomId));
    }
    return Promise.all(tasks);
  }

  function refreshLists(classroomId) {
    var id = parseInt(classroomId, 10);
    if (!isFinite(id) || id <= 0) {
      return Promise.resolve([]);
    }
    var cachedAssigned = store() ? store().getClassroomWordLists(id) : [];
    var cachedCatalog = store() ? store().getWordListCatalog() : [];
    renderWordLists(id, cachedAssigned, cachedCatalog);
    if (!api()) {
      return Promise.resolve(cachedAssigned);
    }
    if (!navigator.onLine) {
      feedback("Sin conexión: muestra las listas guardadas en este dispositivo.");
      return Promise.resolve(cachedAssigned);
    }
    var tasks = [api().listClassroomLists(id)];
    if (isTeacher(state.role)) {
      tasks.push(api().listWordLists());
    }
    return Promise.all(tasks)
      .then(function (results) {
        var assigned = Array.isArray(results[0]) ? results[0] : [];
        var catalog = Array.isArray(results[1]) ? results[1] : cachedCatalog;
        if (store()) {
          store().saveClassroomWordLists(id, assigned);
          if (isTeacher(state.role)) {
            store().saveWordListCatalog(catalog);
          }
        }
        renderWordLists(id, assigned, catalog);
        return assigned;
      })
      .catch(function (error) {
        renderWordLists(id, cachedAssigned, cachedCatalog);
        feedback(
          error && error.status === 404
            ? "Ya no tienes acceso a las listas de esta aula."
            : "Sin conexión: muestra las listas guardadas en este dispositivo."
        );
        return cachedAssigned;
      });
  }

  function optimisticAssignment(listId) {
    var item = state.catalog.filter(function (candidate) {
      return String(candidate.id) === String(listId);
    })[0];
    if (!item) {
      return state.assigned.slice();
    }
    var updated = state.assigned.slice();
    var exists = updated.some(function (candidate) {
      return String(candidate.id) === String(listId);
    });
    if (!exists) {
      updated.push({
        id: item.id,
        name: item.name,
        description: item.description,
        classroom_id: item.classroom_id,
        teacher_id: item.teacher_id,
        created_at: item.created_at,
        word_count: item.word_count,
        assigned_at: new Date().toISOString()
      });
    }
    return updated;
  }

  function assignList(classroomId, listId) {
    if (!api() || !isTeacher(state.role)) {
      return Promise.resolve(null);
    }
    var path = "/api/classrooms/" + classroomId + "/lists";
    var payload = { word_list_ids: [parseInt(listId, 10)] };
    if (!navigator.onLine) {
      var queuedAssigned = optimisticAssignment(listId);
      if (store()) {
        store().saveClassroomWordLists(classroomId, queuedAssigned);
      }
      renderWordLists(classroomId, queuedAssigned, state.catalog);
      return queueMutation(
        path,
        "POST",
        payload,
        "Asignación guardada aquí. Se enviará al volver la conexión."
      );
    }
    setBusy(true);
    return api()
      .assignClassroomLists(classroomId, payload.word_list_ids)
      .then(function (assigned) {
        if (store()) {
          store().saveClassroomWordLists(classroomId, assigned);
        }
        renderWordLists(classroomId, assigned, state.catalog);
        feedback("Lista asignada. Ya está disponible para el aula.");
        return assigned;
      })
      .catch(function (error) {
        if (isOfflineError(error)) {
          var queued = optimisticAssignment(listId);
          if (store()) {
            store().saveClassroomWordLists(classroomId, queued);
          }
          renderWordLists(classroomId, queued, state.catalog);
          return queueMutation(
            path,
            "POST",
            payload,
            "Asignación guardada aquí. Se enviará al volver la conexión."
          );
        }
        feedback(error && error.message ? error.message : "No se pudo asignar la lista.");
        return null;
      })
      .then(function (result) {
        setBusy(false);
        return result;
      });
  }

  function unassignList(classroomId, listId) {
    if (!api() || !isTeacher(state.role)) {
      return Promise.resolve(null);
    }
    var path = "/api/classrooms/" + classroomId + "/lists/" + listId;
    var remaining = state.assigned.filter(function (item) {
      return String(item.id) !== String(listId);
    });
    if (!navigator.onLine) {
      if (store()) {
        store().saveClassroomWordLists(classroomId, remaining);
      }
      renderWordLists(classroomId, remaining, state.catalog);
      return queueMutation(
        path,
        "DELETE",
        null,
        "Lista quitada aquí. El cambio se enviará al volver la conexión."
      );
    }
    setBusy(true);
    return api()
      .unassignClassroomList(classroomId, listId)
      .then(function () {
        if (store()) {
          store().saveClassroomWordLists(classroomId, remaining);
        }
        renderWordLists(classroomId, remaining, state.catalog);
        feedback("Lista desasignada. La lista original sigue disponible.");
        return remaining;
      })
      .catch(function (error) {
        if (isOfflineError(error)) {
          if (store()) {
            store().saveClassroomWordLists(classroomId, remaining);
          }
          renderWordLists(classroomId, remaining, state.catalog);
          return queueMutation(
            path,
            "DELETE",
            null,
            "Lista quitada aquí. El cambio se enviará al volver la conexión."
          );
        }
        feedback(error && error.message ? error.message : "No se pudo quitar la lista.");
        return null;
      })
      .then(function (result) {
        setBusy(false);
        return result;
      });
  }

  function findListPuzzle(puzzles, listId, listName) {
    var id = parseInt(listId, 10);
    var items = Array.isArray(puzzles) ? puzzles : [];
    if (!isFinite(id) || id <= 0) {
      return null;
    }
    var pattern = new RegExp("\\(lista\\s+" + id + "\\)(?:\\s*#\\d+)?", "i");
    var match = items.filter(function (puzzle) {
      return (
        String(puzzle.word_list_id || "") === String(id) ||
        pattern.test(String(puzzle.title || ""))
      );
    })[0];
    if (match) {
      return match;
    }
    if (!listName) {
      return null;
    }
    return items.filter(function (puzzle) {
      return String(puzzle.title || "").trim().indexOf(String(listName).trim()) === 0;
    })[0] || null;
  }

  function showGameView() {
    if (window.CruciViews && typeof window.CruciViews.show === "function") {
      window.CruciViews.show("tablero");
    }
  }

  function applyPracticePuzzle(puzzle, listName) {
    if (!puzzle || puzzle.id === undefined || puzzle.id === null) {
      feedback("Esta lista todavía no tiene un crucigrama disponible.");
      return false;
    }
    var select = query("[data-puzzle-select]");
    if (!select) {
      feedback("Abre la sección de crucigramas para practicar esta lista.");
      return false;
    }
    var exists = Array.prototype.some.call(select.options, function (option) {
      return String(option.value) === String(puzzle.id);
    });
    if (!exists) {
      var option = element(
        "option",
        null,
        String(puzzle.title || "CRUCIGRAMA") + " · " + String(puzzle.cefr_level || "")
      );
      option.value = String(puzzle.id);
      select.appendChild(option);
    }
    select.value = String(puzzle.id);
    var change = document.createEvent("HTMLEvents");
    change.initEvent("change", true, false);
    select.dispatchEvent(change);
    showGameView();
    feedback("Crucigrama de la lista " + listName + " abierto en el tablero.");
    return true;
  }

  function finishPractice(classroomId, puzzle, listName) {
    var done = applyPracticePuzzle(puzzle, listName);
    if (done) {
      renderWordLists(classroomId, state.assigned, state.catalog);
    }
    return done;
  }

  function practiceList(classroomId, listId) {
    if (listId === undefined || listId === null || String(listId) === "") {
      feedback("Falta el ID de la lista; vuelve a abrir el aula.");
      return Promise.resolve(false);
    }
    var assigned = state.assigned.filter(function (item) {
      return String(item.id) === String(listId);
    })[0];
    var name = assigned ? assigned.name : "tu lista";
    var cached = store() ? store().getClassroomPuzzles(classroomId) : [];
    var cachedMatch = findListPuzzle(cached, listId, name);
    if (!navigator.onLine) {
      if (!cachedMatch) {
        feedback("Sin conexión: abre el crucigrama de esta lista cuando vuelva la conexión.");
        return Promise.resolve(false);
      }
      return Promise.resolve(finishPractice(classroomId, cachedMatch, name));
    }
    if (!api()) {
      feedback("La API no está lista para abrir el crucigrama de esta lista.");
      return Promise.resolve(false);
    }
    return api()
      .listClassroomPuzzles(classroomId)
      .then(function (puzzles) {
        if (store()) {
          store().saveClassroomPuzzles(classroomId, puzzles);
        }
        var match = findListPuzzle(puzzles, listId, name);
        if (match) {
          return finishPractice(classroomId, match, name);
        }
        if (
          !api() ||
          typeof api().generateClassroomListPuzzle !== "function"
        ) {
          feedback("Esta lista todavía no tiene un crucigrama disponible.");
          return false;
        }
        return api()
          .generateClassroomListPuzzle(classroomId, listId)
          .then(function (fresh) {
            if (!fresh || fresh.id === undefined || fresh.id === null) {
              feedback("No se pudo preparar el crucigrama de esta lista.");
              return false;
            }
            if (store()) {
              store().saveClassroomPuzzles(
                classroomId,
                (puzzles || []).concat([fresh])
              );
            }
            return finishPractice(classroomId, fresh, name);
          });
      })
      .catch(function () {
        if (cachedMatch) {
          return finishPractice(classroomId, cachedMatch, name);
        }
        feedback("No se pudo abrir el crucigrama de esta lista.");
        return false;
      });
  }

  function cachedList() {
    if (!store()) {
      return [];
    }
    return store().getClassroomList(listKey());
  }

  function refresh() {
    if (!state.user || !api()) {
      return Promise.resolve([]);
    }
    var cached = cachedList();
    renderList(cached);
    if (!navigator.onLine) {
      feedback("Sin conexión: muestra las aulas guardadas en este dispositivo.");
      return Promise.resolve(cached);
    }
    return api()
      .listClassrooms(listKey(), isTeacher(state.role))
      .then(function (classrooms) {
        if (store()) {
          store().saveClassroomList(listKey(), classrooms);
        }
        renderList(classrooms);
        feedback("Aulas al día. Elige una para ver su detalle.");
        return classrooms;
      })
      .catch(function (error) {
        renderList(cached);
        if (error && error.status === 401) {
          feedback("Entra de nuevo para consultar tus aulas.");
        } else {
          feedback("Sin conexión: muestra las aulas guardadas en este dispositivo.");
        }
        return cached;
      });
  }

  function showDetail(classroomId) {
    if (!api()) {
      return Promise.resolve(null);
    }
    var id = parseInt(classroomId, 10);
    var cached = store() ? store().getClassroomDetail(id) : null;
    if (cached && cached.id) {
      renderDetail(cached);
    }
    if (!navigator.onLine) {
      return refreshClassroomExtras(id).then(function () {
        feedback("Sin conexión: muestra el detalle y las listas guardados aquí.");
        return cached;
      });
    }
    return api()
      .getClassroom(id)
      .then(function (classroom) {
        if (classroom && store()) {
          store().saveClassroomDetail(classroom);
        }
        renderDetail(classroom);
        feedback("Detalle al día. Elige una lista cuando quieras.");
        return refreshClassroomExtras(id).then(function () {
          return classroom;
        });
      })
      .catch(function (error) {
        if (error && error.status === 404) {
          feedback("Ya no tienes acceso a esta aula.");
          var detail = query("[data-classroom-detail]");
          if (detail) {
            detail.hidden = true;
          }
          var listSection = query("[data-classroom-lists]");
          if (listSection) {
            listSection.hidden = true;
          }
          var progressSection = query("[data-classroom-progress]");
          if (progressSection) {
            progressSection.hidden = true;
          }
          state.detail = null;
          state.assigned = [];
          state.progress = null;
        } else if (error && error.status === 401) {
          feedback("Tu sesión venció. Entra de nuevo para gestionar listas del aula.");
        } else {
          feedback("Sin conexión: muestra el detalle guardado en este dispositivo.");
        }
        return cached;
      });
  }

  function queueMutation(path, method, body, message) {
    if (store()) {
      store().enqueue({ url: path, method: method, body: body });
    }
    feedback(message);
    return Promise.resolve({ queued: true });
  }

  function isOfflineError(error) {
    return !error || error.status === undefined || error.status === 0;
  }

  function mutateClassroom(classroomId, payload, successMessage, queuedMessage) {
    if (!api() || !state.user) {
      return Promise.resolve(null);
    }
    var path = "/api/classrooms/" + classroomId;
    if (!navigator.onLine) {
      return queueMutation(path, "PATCH", payload, queuedMessage);
    }
    setBusy(true);
    return api()
      .updateClassroom(classroomId, payload)
      .then(function (classroom) {
        if (classroom && store()) {
          store().saveClassroomDetail(classroom);
        }
        feedback(successMessage);
        return refresh().then(function () {
          return classroom;
        });
      })
      .catch(function (error) {
        if (isOfflineError(error)) {
          return queueMutation(path, "PATCH", payload, queuedMessage);
        }
        feedback(error && error.message ? error.message : "No se pudo actualizar el aula.");
        return null;
      })
      .then(function (result) {
        setBusy(false);
        return result;
      });
  }

  function notifySession() {
    if (api() && typeof api().setTeacherClassroomCount === "function") {
      if (isTeacher(state.role)) {
        api().setTeacherClassroomCount(Array.isArray(state.list) ? state.list.length : 0);
      } else {
        api().setTeacherClassroomCount(null);
      }
    }
    if (api() && typeof api().setActiveClassroom === "function") {
      if (isStudent(state.role)) {
        var name = state.detail && state.detail.name ? state.detail.name : null;
        if (!name && Array.isArray(state.list) && state.list.length === 1) {
          name = state.list[0].name;
        }
        api().setActiveClassroom(name);
      } else {
        api().setActiveClassroom(null);
      }
    }
  }

  function applyVisibility(user) {
    state.user = user || null;
    state.role = user && user.role ? String(user.role).toLowerCase() : null;
    var panel = query("[data-classrooms-panel]");
    var detail = query("[data-classroom-detail]");
    var listSection = query("[data-classroom-lists]");
    var progressSection = query("[data-classroom-progress]");
    var create = query("[data-classroom-create]");
    var join = query("[data-classroom-join]");
    var intro = query("[data-classrooms-intro]");
    var adminNote = query("[data-classrooms-admin-note]");

    if (!panel) {
      return;
    }
    panel.hidden = !(state.user && (isTeacher(state.role) || isStudent(state.role)));
    if (detail) {
      detail.hidden = true;
    }
    if (listSection) {
      listSection.hidden = true;
    }
    if (progressSection) {
      progressSection.hidden = true;
    }
    progressStatus("");
    state.detail = null;
    state.assigned = [];
    state.catalog = [];
    state.progress = null;
    if (!state.user) {
      state.list = [];
      renderList([]);
      notifySession();
      return;
    }
    if (isAdmin(state.role)) {
      if (adminNote) {
        adminNote.hidden = false;
        adminNote.textContent = "La gestión de aulas y alumnos es del rol Docente. Desde Admin puedes supervisar usuarios y catálogos globales.";
      }
      state.list = [];
      renderList([]);
      feedback("");
      notifySession();
      return;
    }
    if (adminNote) {
      adminNote.hidden = true;
      adminNote.textContent = "";
    }
    if (create) {
      create.hidden = !isTeacher(state.role);
    }
    if (join) {
      join.hidden = !isStudent(state.role);
    }
    if (intro) {
      intro.textContent = isTeacher(state.role)
        ? "Crea aulas, comparte el código y asigna listas desde el detalle."
        : "Entra con el código de tu docente. Tus aulas y listas quedan guardadas aquí .";
    }
    refresh();
  }

  function handleCreate(event) {
    event.preventDefault();
    var form = query("[data-classroom-create]");
    if (!form || !isTeacher(state.role)) {
      return;
    }
    var payload = {
      name: form.elements.name.value.trim(),
      description: form.elements.description.value.trim() || null
    };
    if (!payload.name) {
      feedback("Escribe un nombre para el aula.");
      return;
    }
    if (!navigator.onLine) {
      return queueMutation(
        "/api/classrooms",
        "POST",
        payload,
        "Aula guardada aquí. Se creará al volver la conexión."
      );
    }
    setBusy(true);
    return api()
      .createClassroom(payload)
      .then(function (classroom) {
        form.reset();
        if (classroom && store()) {
          store().saveClassroomDetail(classroom);
        }
        feedback("Aula creada. Código: " + String(classroom.join_code || "").toUpperCase());
        return refresh();
      })
      .catch(function (error) {
        if (isOfflineError(error)) {
          return queueMutation(
            "/api/classrooms",
            "POST",
            payload,
            "Aula guardada aquí. Se creará al volver la conexión."
          );
        }
        feedback(error && error.message ? error.message : "No se pudo crear el aula.");
        return null;
      })
      .then(function (result) {
        setBusy(false);
        return result;
      });
  }

  function handleJoin(event) {
    event.preventDefault();
    var form = query("[data-classroom-join]");
    if (!form) {
      return;
    }
    var code = form.elements.join_code.value.trim().toUpperCase();
    if (!code) {
      feedback("Escribe el código que te dio tu docente.");
      return;
    }
    if (!navigator.onLine) {
      return queueMutation(
        "/api/classrooms/join",
        "POST",
        { join_code: code },
        "Código guardado aquí. Te unirás al volver la conexión."
      );
    }
    setBusy(true);
    return api()
      .joinClassroom(code)
      .then(function (classroom) {
        form.reset();
        if (classroom && store()) {
          store().saveClassroomDetail(classroom);
        }
        feedback("Ya estás en " + classroom.name + ".");
        return refresh();
      })
      .catch(function (error) {
        if (isOfflineError(error)) {
          return queueMutation(
            "/api/classrooms/join",
            "POST",
            { join_code: code },
            "Código guardado aquí. Te unirás al volver la conexión."
          );
        }
        feedback(
          error && error.status === 404
            ? "Código no encontrado o aula archivada."
            : "No se pudo unir al aula."
        );
        return null;
      })
      .then(function (result) {
        setBusy(false);
        return result;
      });
  }

  function showEdit(classroom) {
    var form = query("[data-classroom-edit]");
    if (!form || !isTeacher(state.role)) {
      return;
    }
    form.hidden = false;
    form.elements.classroom_id.value = String(classroom.id);
    form.elements.name.value = classroom.name || "";
    form.elements.description.value = classroom.description || "";
    form.elements.status.value = classroom.status === "archived" ? "archived" : "active";
    form.elements.regenerate_code.checked = false;
    var title = query("[data-edit-title]");
    if (title) {
      title.textContent = "EDITAR: " + classroom.name;
    }
    if (typeof form.scrollIntoView === "function") {
      form.scrollIntoView({ block: "nearest" });
    }
  }

  function handleEdit(event) {
    event.preventDefault();
    var form = query("[data-classroom-edit]");
    if (!form || !isTeacher(state.role)) {
      return;
    }
    var payload = {
      name: form.elements.name.value.trim(),
      description: form.elements.description.value.trim() || null,
      status: form.elements.status.value,
      regenerate_code: form.elements.regenerate_code.checked === true
    };
    if (!payload.name) {
      feedback("Escribe un nombre para el aula.");
      return;
    }
    return mutateClassroom(
      form.elements.classroom_id.value,
      payload,
      "Aula actualizada.",
      "Cambios guardados aquí. Se enviarán al volver la conexión."
    ).then(function (result) {
      if (result) {
        form.hidden = true;
      }
      return result;
    });
  }

  function removeStudent(classroomId, studentId) {
    if (!api() || !isTeacher(state.role)) {
      return Promise.resolve(null);
    }
    var ok = window.confirm("Vas a quitar a este estudiante del aula. Podrá volver a entrar con el código cuando quiera. ¿Continuar? ");
    if (!ok) {
      return Promise.resolve(null);
    }
    setBusy(true);
    return api()
      .removeClassroomStudent(classroomId, studentId)
      .then(function () {
        feedback("Estudiante dado de baja del aula.");
        return showDetail(classroomId).then(function () {
          return refresh();
        });
      })
      .catch(function (error) {
        feedback(error && error.message ? error.message : "No se pudo dar de baja al estudiante.");
        return null;
      })
      .then(function (result) {
        setBusy(false);
        return result;
      });
  }

  function leaveClassroomAction(classroomId) {
    if (!api() || !isStudent(state.role)) {
      return Promise.resolve(null);
    }
    var ok = window.confirm("Vas a salir de esta aula. Puedes volver a entrar más tarde con el código. ¿Continuar? ");
    if (!ok) {
      return Promise.resolve(null);
    }
    setBusy(true);
    return api()
      .leaveClassroom(classroomId)
      .then(function () {
        feedback("Saliste del aula. Puedes volver cuando quieras.");
        var detail = query("[data-classroom-detail]");
        if (detail) {
          detail.hidden = true;
        }
        state.detail = null;
        notifySession();
        return refresh();
      })
      .catch(function (error) {
        feedback(error && error.message ? error.message : "No se pudo salir del aula en este momento.");
        return null;
      })
      .then(function (result) {
        setBusy(false);
        return result;
      });
  }

  function handleListClick(event) {
    var button = event.target.closest("[data-classroom-action]");
    if (!button) {
      return;
    }
    var id = button.getAttribute("data-classroom-id");
    var action = button.getAttribute("data-classroom-action");
    if (action === "detail") {
      showDetail(id);
      return;
    }
    if (action === "leave") {
      leaveClassroomAction(id);
      return;
    }
    var classroom = state.list.filter(function (item) {
      return String(item.id) === String(id);
    })[0];
    if (!classroom) {
      return;
    }
    if (action === "edit") {
      showEdit(classroom);
      return;
    }
    if (action === "archive") {
      mutateClassroom(
        id,
        { status: classroom.status === "archived" ? "active" : "archived" },
        "Estado del aula actualizado.",
        "Cambio guardado aquí . Se enviará al volver la conexi? n."
      );
      return;
    }
    if (action === "regenerate") {
      mutateClassroom(
        id,
        { regenerate_code: true },
        "Código del aula renovado.",
        "Cambio guardado aquí . Se enviará al volver la conexi? n."
      );
    }
  }

  function handleClassroomListClick(event) {
    var studentButton = event.target.closest("[data-student-action]");
    if (studentButton) {
      var studentAction = studentButton.getAttribute("data-student-action");
      if (studentAction === "remove") {
        removeStudent(studentButton.getAttribute("data-classroom-id"), studentButton.getAttribute("data-student-id"));
      }
      return;
    }
    var button = event.target.closest("[data-list-action]");
    if (!button) {
      return;
    }
    var classroomId = button.getAttribute("data-classroom-id");
    var listId = button.getAttribute("data-list-id");
    var action = button.getAttribute("data-list-action");
    if (action === "assign") {
      assignList(classroomId, listId);
      return;
    }
    if (action === "unassign") {
      unassignList(classroomId, listId);
      return;
    }
    if (action === "edit-list") {
      startEditList(classroomId, listId);
      return;
    }
    if (action === "practice") {
      practiceList(classroomId, listId);
    }
  }

  function wire() {
    var create = query("[data-classroom-create]");
    var join = query("[data-classroom-join]");
    var edit = query("[data-classroom-edit]");
    var list = query("[data-classroom-list]");
    var lists = query("[data-classroom-lists]");
    var progressRefresh = query("[data-progress-refresh]");
    var close = query("[data-detail-close]");
    var cancel = query("[data-edit-cancel]");

    if (create) {
      create.addEventListener("submit", handleCreate);
    }
    if (join) {
      join.addEventListener("submit", handleJoin);
    }
    if (edit) {
      edit.addEventListener("submit", handleEdit);
      if (cancel) {
        cancel.addEventListener("click", function () {
          edit.hidden = true;
        });
      }
    }
    if (list) {
      list.addEventListener("click", handleListClick);
    }
    if (lists) {
      lists.addEventListener("click", handleClassroomListClick);
    }
    var listForm = query("[data-list-form]");
    if (listForm) {
      listForm.addEventListener("submit", handleListFormSubmit);
    }
    var listSave = query("[data-list-save]");
    if (listSave && listForm) {
      listSave.addEventListener("click", function (event) {
        event.preventDefault();
        listFormStatus("");
        if (typeof listForm.requestSubmit === "function") {
          listForm.requestSubmit(listSave);
        } else {
          handleListFormSubmit({ preventDefault: function () {} });
        }
      });
    }
    var listCancel = query("[data-list-cancel]");
    if (listCancel) {
      listCancel.addEventListener("click", function () { resetListForm(); });
    }
    if (progressRefresh) {
      progressRefresh.addEventListener("click", function () {
        if (state.detail) {
          refreshGroupProgress(state.detail.id);
        }
      });
    }
    if (close) {
      close.addEventListener("click", function () {
        var detail = query("[data-classroom-detail]");
        if (detail) {
          detail.hidden = true;
        }
        var progressSection = query("[data-classroom-progress]");
        if (progressSection) {
          progressSection.hidden = true;
        }
      });
    }

    document.addEventListener("cruciword:authchange", function (event) {
      applyVisibility(event.detail ? event.detail.user : null);
    });

    var current = api() && typeof api().currentUser === "function" ? api().currentUser() : null;
    applyVisibility(current);
  }

  window.CruciClassrooms = {
    refresh: refresh,
    showDetail: showDetail,
    refreshLists: refreshLists,
    refreshGroupProgress: refreshGroupProgress,
    refreshClassroomExtras: refreshClassroomExtras,
    currentList: function () {
      return state.list;
    }
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", wire);
  } else {
    wire();
  }
}());
