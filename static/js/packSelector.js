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

  var state = {
    packs: [],
    packsLoaded: false,
    block: null,
    blockRequest: 0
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
    var puzzleId = puzzleSelect ? puzzleSelect.value : "1";
    setStatus("", "");
    return window.CruciBoard.loadPuzzle(puzzleId);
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
    setVisible(packControls, packsMode);
    setVisible(puzzleControls, !packsMode);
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
    setVisible(packControls, false);
    setVisible(puzzleControls, true);
    return false;
  }

  function wire() {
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
  }
}());
