(function () {
  "use strict";

  var board = document.querySelector("[data-demo-board]");
  if (!board) {
    return;
  }

  var sourceSelect = board.querySelector("[data-source-select]");
  var packControls = board.querySelector("[data-pack-controls]");
  var puzzleControls = board.querySelector("[data-puzzle-controls]");
  var packSelect = board.querySelector("[data-pack-select]");
  var blockSelect = board.querySelector("[data-block-select]");
  var miniSelect = board.querySelector("[data-mini-select]");
  var packStatus = board.querySelector("[data-pack-status]");
  var puzzleSelect = board.querySelector("[data-puzzle-select]");
  var globalLists = board.querySelector("[data-global-lists]");
  var globalListOptions = board.querySelector("[data-global-list-options]");
  var globalListStatus = board.querySelector("[data-global-list-status]");

  var state = {
    packs: [],
    packsLoaded: false,
    block: null,
    blockRequest: 0,
    globalPuzzles: {}
  };

  function api() {
    return window.CruciApi;
  }

  function practice() {
    return window.CruciPractice;
  }

  function savedSelection() {
    var client = practice();
    return client && typeof client.current === "function" ? client.current() : null;
  }

  function setStatus(message, kind) {
    if (!packStatus) {
      return;
    }
    packStatus.className = "cw-feedback" + (kind ? " cw-feedback--" + kind : "");
    packStatus.textContent = message;
  }

  function setVisible(element, visible) {
    if (element) {
      element.hidden = !visible;
    }
  }

  function findById(items, field, value) {
    for (var index = 0; index < items.length; index += 1) {
      if (String(items[index][field]) === String(value)) {
        return items[index];
      }
    }
    return null;
  }

  function fillSelect(select, items, field, label, previous) {
    if (!select) {
      return null;
    }
    var list = Array.isArray(items) ? items : [];
    select.innerHTML = "";
    if (!list.length) {
      return null;
    }
    list.forEach(function (item) {
      var option = document.createElement("option");
      option.value = String(item[field]);
      option.textContent = label(item);
      select.appendChild(option);
    });
    var selected = list.some(function (item) {
      return String(item[field]) === String(previous);
    })
      ? String(previous)
      : String(list[0][field]);
    select.value = selected;
    return selected;
  }

  function currentPack() {
    if (!packSelect) {
      return null;
    }
    return findById(state.packs, "pack_id", packSelect.value);
  }

  function showMini(miniId) {
    if (!state.block || !window.CruciBoard || typeof window.CruciBoard.loadPackMini !== "function") {
      return null;
    }
    var mini = findById(state.block.minis || [], "mini_id", miniId);
    if (!mini) {
      return null;
    }
    var detail = window.CruciBoard.loadPackMini(mini, {
      packId: state.block.pack_id,
      blockId: state.block.block_id
    });
    setStatus("Minicrucigrama listo. Escribe a tu ritmo.", "");
    return detail;
  }

  function fetchBlock(packId, blockId, preferredMiniId) {
    var client = api();
    if (!client || typeof client.getPackBlock !== "function") {
      setStatus("Los packs no están disponibles ahora; sigue con tu crucigrama.", "review");
      return Promise.resolve(null);
    }
    var request = state.blockRequest + 1;
    state.blockRequest = request;
    setStatus("Cargando bloque...", "");
    return client
      .getPackBlock(packId, blockId)
      .then(function (block) {
        if (request !== state.blockRequest || !block) {
          return null;
        }
        state.block = block;
        var miniId = fillSelect(
          miniSelect,
          block.minis || [],
          "mini_id",
          function (mini) {
            return mini.title + " · " + String((mini.clues || []).length) + " palabras";
          },
          preferredMiniId || (miniSelect ? miniSelect.value : "")
        );
        if (!miniId) {
          setStatus("Este bloque todavía no tiene minis disponibles.", "review");
          return null;
        }
        return showMini(miniId);
      })
      .catch(function () {
        if (request === state.blockRequest) {
          var boardApi = window.CruciBoard;
          if (boardApi && typeof boardApi.loadCachedDetail === "function") {
            boardApi.loadCachedDetail();
          }
          setStatus("No pudimos cargar el bloque; retomamos tu última partida guardada.", "review");
        }
        return null;
      });
  }

  function selectPack(packId, preferredBlockId, preferredMiniId) {
    var pack = findById(state.packs, "pack_id", packId);
    if (!pack) {
      return Promise.resolve(null);
    }
    var blockId = fillSelect(
      blockSelect,
      pack.blocks || [],
      "block_id",
      function (block) {
        return block.title + " · " + String(block.mini_count) + " minis";
      },
      preferredBlockId || (blockSelect ? blockSelect.value : "")
    );
    if (!blockId) {
      state.block = null;
      if (miniSelect) {
        miniSelect.innerHTML = "";
      }
      setStatus("Este pack todavía no tiene bloques disponibles.", "review");
      return Promise.resolve(null);
    }
    return fetchBlock(pack.pack_id, blockId, preferredMiniId);
  }

  function loadPacks() {
    var client = api();
    if (!client || typeof client.listPacks !== "function") {
      setStatus("Los packs no están disponibles ahora; sigue con tu crucigrama.", "review");
      return Promise.resolve(null);
    }
    var saved = savedSelection();
    if (state.packsLoaded) {
      return selectPack(
        saved && saved.source === "packs" && saved.pack_id
          ? saved.pack_id
          : packSelect
            ? packSelect.value
            : "",
        saved && saved.source === "packs" ? saved.block_id : null,
        saved && saved.source === "packs" ? saved.mini_id : null
      );
    }
    setStatus("Cargando packs...", "");
    return client
      .listPacks()
      .then(function (packs) {
        state.packs = Array.isArray(packs) ? packs : [];
        state.packsLoaded = state.packs.length > 0;
        if (!state.packs.length) {
          setStatus("Todavía no hay packs disponibles.", "review");
          return null;
        }
        var preferredPack =
          saved && saved.source === "packs" && saved.pack_id
            ? saved.pack_id
            : packSelect
              ? packSelect.value
              : "";
        var packId = fillSelect(
          packSelect,
          state.packs,
          "pack_id",
          function (pack) {
            return pack.title + " · " + pack.level;
          },
          preferredPack
        );
        return selectPack(
          packId,
          saved && saved.source === "packs" ? saved.block_id : null,
          saved && saved.source === "packs" ? saved.mini_id : null
        );
      })
      .catch(function () {
        var boardApi = window.CruciBoard;
        if (boardApi && typeof boardApi.loadCachedDetail === "function") {
          boardApi.loadCachedDetail();
        }
        setStatus("No pudimos cargar los packs; retomamos tu última partida guardada.", "review");
        return null;
      });
  }

  function showPuzzles() {
    if (!window.CruciBoard || typeof window.CruciBoard.loadPuzzle !== "function") {
      return Promise.resolve(null);
    }
    if (!puzzleSelect || !puzzleSelect.value) {
      setStatus("Elige el crucigrama que quieres jugar.", "review");
      return Promise.resolve(null);
    }
    var puzzleId = puzzleSelect.value;
    setStatus("", "");
    return window.CruciBoard.loadPuzzle(puzzleId);
  }

  function setGlobalStatus(message) {
    if (globalListStatus) {
      globalListStatus.textContent = message || "";
    }
  }

  function renderGlobalLists(lists) {
    if (!globalLists || !globalListOptions) {
      return;
    }
    var items = Array.isArray(lists) ? lists : [];
    globalLists.hidden =
      !items.length || (!!sourceSelect && sourceSelect.value !== "lists");
    globalListOptions.textContent = "";
    items.forEach(function (item) {
      var card = document.createElement("div");
      card.className = "cw-classroom-card cw-classroom-option";
      var title = document.createElement("h4");
      title.className = "cw-classroom-card__title";
      title.textContent = item.name || "LISTA GLOBAL";
      card.appendChild(title);
      if (item.description) {
        var copy = document.createElement("p");
        copy.className = "cw-classroom-card__copy";
        copy.textContent = item.description;
        card.appendChild(copy);
      }
      var meta = document.createElement("p");
      meta.className = "cw-classroom-card__meta";
      meta.textContent = "PALABRAS: " + Number(item.word_count || 0);
      card.appendChild(meta);
      var button = document.createElement("button");
      button.type = "button";
      button.className = "cw-button";
      button.textContent = "JUGAR LISTA";
      button.setAttribute("data-global-list-id", String(item.id));
      button.setAttribute("data-global-list-name", String(item.name || "LISTA GLOBAL"));
      card.appendChild(button);
      globalListOptions.appendChild(card);
    });
  }

  function globalListKey(listId) {
    return "lista:" + String(listId);
  }

  function cleanListTitle(title) {
    return String(title || "LISTA GLOBAL").replace(/\s*#\d+\s*$/, "").trim();
  }

  function globalPuzzleOption(listId) {
    if (!puzzleSelect) {
      return null;
    }
    var key = globalListKey(listId);
    var found = null;
    Array.prototype.some.call(puzzleSelect.options, function (option) {
      if (option.getAttribute("data-list-key") === key) {
        found = option;
        return true;
      }
      return false;
    });
    return found;
  }

  function ensureGlobalPuzzleOption(puzzle, listId) {
    if (!puzzleSelect || !puzzle || puzzle.id === undefined || puzzle.id === null) {
      return false;
    }
    var target = String(puzzle.id);
    var key = globalListKey(listId);
    Array.prototype.slice.call(puzzleSelect.options).forEach(function (option) {
      if (
        option.getAttribute("data-list-key") === key &&
        String(option.value) !== target
      ) {
        puzzleSelect.removeChild(option);
      }
    });
    var option = globalPuzzleOption(listId);
    if (!option) {
      option = document.createElement("option");
      option.setAttribute("data-list-key", key);
      puzzleSelect.appendChild(option);
    }
    option.value = target;
    option.textContent = cleanListTitle(puzzle.title) + " · " + String(puzzle.cefr_level || "");
    puzzleSelect.value = target;
    state.globalPuzzles[listId] = puzzle;
    return true;
  }

  function dispatchPuzzleChange() {
    if (!puzzleSelect) {
      return;
    }
    var change = document.createEvent("HTMLEvents");
    change.initEvent("change", true, false);
    puzzleSelect.dispatchEvent(change);
  }

  function openSelectedGlobalPuzzle(puzzle) {
    if (!ensureGlobalPuzzleOption(puzzle, puzzle._list_id)) {
      setGlobalStatus("No se pudo seleccionar el crucigrama de esta lista.");
      return Promise.resolve(null);
    }
    dispatchPuzzleChange();
    setGlobalStatus("Crucigrama de lista global listo. Abriendo tu partida...");
    showView("tablero");
    return Promise.resolve(puzzle);
  }

  function generateGlobalPuzzle(listId) {
    var client = api();
    if (!client || typeof client.generateGlobalListPuzzle !== "function") {
      setGlobalStatus("Las listas globales no están disponibles ahora.");
      return Promise.resolve(null);
    }
    setGlobalStatus("Preparando lista global...");
    return client
      .generateGlobalListPuzzle(listId)
      .then(function (puzzle) {
        if (!puzzle || puzzle.id === undefined || puzzle.id === null) {
          setGlobalStatus("No se pudo preparar el crucigrama de esta lista.");
          return null;
        }
        puzzle._list_id = listId;
        return openSelectedGlobalPuzzle(puzzle);
      })
      .catch(function () {
        setGlobalStatus("No se pudo cargar la lista global.");
        return null;
      });
  }

  function playGlobalList(listId) {
    var existing = globalPuzzleOption(listId);
    if (!existing) {
      return generateGlobalPuzzle(listId);
    }
    var client = api();
    puzzleSelect.value = existing.value;
    setGlobalStatus("Abriendo el crucigrama de esta lista...");
    var loaded = client && window.CruciBoard && typeof window.CruciBoard.loadPuzzle === "function"
      ? window.CruciBoard.loadPuzzle(existing.value)
      : Promise.resolve(null);
    return Promise.resolve(loaded)
      .then(function (detail) {
        if (detail) {
          showView("tablero");
          setGlobalStatus("Crucigrama de lista global listo. Abriendo tu partida...");
          return detail;
        }
        return generateGlobalPuzzle(listId).then(function (puzzle) {
          if (puzzle && puzzle.id !== undefined && puzzle.id !== null) {
            puzzle._list_id = listId;
            return openSelectedGlobalPuzzle(puzzle);
          }
          return null;
        });
      })
      .catch(function () {
        return generateGlobalPuzzle(listId);
      });
  }

  function loadGlobalLists() {
    var client = api();
    if (!client || typeof client.listGlobalWordLists !== "function") {
      return Promise.resolve(null);
    }
    return client
      .listGlobalWordLists()
      .then(function (lists) {
        renderGlobalLists(lists);
        return lists;
      })
      .catch(function () {
        renderGlobalLists([]);
        setGlobalStatus("No se pudieron cargar las listas globales.");
        return null;
      });
  }

  function showView(name) {
    if (window.CruciViews && typeof window.CruciViews.show === "function") {
      window.CruciViews.show(name);
    }
  }

  function next() {
    if (state.block && miniSelect && miniSelect.options.length) {
      var miniIndex = miniSelect.selectedIndex;
      if (miniIndex >= 0 && miniIndex + 1 < miniSelect.options.length) {
        miniSelect.value = miniSelect.options[miniIndex + 1].value;
        showMini(miniSelect.value);
        showView("tablero");
        return true;
      }
      var pack = currentPack();
      if (pack && blockSelect && blockSelect.options.length) {
        var blockIndex = blockSelect.selectedIndex;
        if (blockIndex >= 0 && blockIndex + 1 < blockSelect.options.length) {
          var nextBlockId = blockSelect.options[blockIndex + 1].value;
          blockSelect.value = nextBlockId;
          return fetchBlock(pack.pack_id, nextBlockId).then(function (detail) {
            if (detail) {
              showView("tablero");
            }
            return !!detail;
          });
        }
      }
      return false;
    }
    if (
      puzzleSelect &&
      puzzleSelect.options.length &&
      puzzleSelect.selectedIndex + 1 < puzzleSelect.options.length
    ) {
      puzzleSelect.value =
        puzzleSelect.options[puzzleSelect.selectedIndex + 1].value;
      if (window.CruciBoard && typeof window.CruciBoard.loadPuzzle === "function") {
        window.CruciBoard.loadPuzzle(puzzleSelect.value);
      }
      showView("tablero");
      return true;
    }
    return false;
  }

  function advance() {
    var moved = next();
    if (moved && typeof moved.then === "function") {
      return moved.then(function (ok) {
        if (ok === false) {
          showView("portada");
        }
        return true;
      });
    }
    if (!moved) {
      showView("portada");
    }
    return true;
  }

  function setSource(source) {
    var packsMode = source === "packs";
    var listsMode = source === "lists";
    setVisible(packControls, packsMode);
    setVisible(puzzleControls, !packsMode && !listsMode);
    if (listsMode && globalListOptions) {
      setVisible(globalLists, globalListOptions.children.length > 0);
      return Promise.resolve(null);
    }
    setVisible(globalLists, false);
    if (packsMode) {
      return loadPacks();
    }
    return showPuzzles();
  }

  function applySavedSelection() {
    var saved = savedSelection();
    if (!saved) {
      return false;
    }
    if (sourceSelect) {
      sourceSelect.value = saved.source;
    }
    if (saved.source === "packs") {
      setSource("packs");
      return true;
    }
    if (sourceSelect) {
      sourceSelect.value = "puzzles";
    }
    setSource("puzzles");
    return false;
  }

  function wire() {
    if (globalListOptions) {
      globalListOptions.addEventListener("click", function (event) {
        var button = event.target && event.target.closest
          ? event.target.closest("[data-global-list-id]")
          : null;
        if (button) {
          playGlobalList(button.getAttribute("data-global-list-id"));
        }
      });
    }
    if (sourceSelect) {
      sourceSelect.addEventListener("change", function () {
        setSource(sourceSelect.value);
      });
    }
    if (packSelect) {
      packSelect.addEventListener("change", function () {
        selectPack(packSelect.value);
      });
    }
    if (blockSelect) {
      blockSelect.addEventListener("change", function () {
        var pack = currentPack();
        if (pack) {
          fetchBlock(pack.pack_id, blockSelect.value);
        }
      });
    }
    if (miniSelect) {
      miniSelect.addEventListener("change", function () {
        showMini(miniSelect.value);
      });
    }
    var nextButtons = document.querySelectorAll("[data-next-mini]");
    Array.prototype.forEach.call(nextButtons, function (button) {
      button.addEventListener("click", function () {
        advance();
      });
    });
  }

  wire();
  loadGlobalLists();
  if (typeof document !== "undefined" && typeof document.addEventListener === "function") {
    document.addEventListener("cruciword:practicerestored", applySavedSelection);
    document.addEventListener("cruciword:practicescopechange", applySavedSelection);
  }
  window.CruciPacks = {
    next: advance
  };
  if (sourceSelect && savedSelection() && savedSelection().source === "packs") {
    setSource("packs");
  } else if (sourceSelect && sourceSelect.value === "packs") {
    setSource("packs");
  } else if (sourceSelect && sourceSelect.value === "lists") {
    setSource("lists");
  }
}());
