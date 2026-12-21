(function () {
  "use strict";

  var board = document.querySelector("[data-demo-board]");
  if (!board) {
    return;
  }

  var grid = board.querySelector("[data-board-grid]");
  var clueList = board.querySelector("[data-clue-list]");
  var levelSelect = board.querySelector("[data-level-select]");
  var puzzleSelect = board.querySelector("[data-puzzle-select]");
  var clue = board.querySelector("[data-clue-text]");
  var cluePanel = board.querySelector("[data-active-clue-panel]");
  var clueNumber = board.querySelector("[data-clue-number]");
  var clueCopy = board.querySelector("[data-clue-copy]");
  var clueExample = board.querySelector("[data-clue-example]");
  var hintButton = board.querySelector("[data-clue-hint]");
  var checkStatus = board.querySelector("[data-check-status]");
  var scoreStatus = board.querySelector("[data-score-status]");

  var state = {
    puzzleId: parseInt(board.getAttribute("data-puzzle-id"), 10) || 1,
    mode: "puzzle",
    packContext: null,
    detail: null,
    puzzles: [],
    completionPlayed: false,
    summaryShown: false,
    activeClueKey: "",
    hintsByWord: {},
    startedAt: 0
  };

  var neutralStatus = "Escribe y pulsa ✓ cuando quieras ver tu avance.";

  function storage() {
    return window.CruciStorage;
  }

  function api() {
    return window.CruciApi;
  }

  function practice() {
    return window.CruciPractice;
  }

  function globalListIdFromDetail(detail) {
    var client = practice();
    if (client && typeof client.globalListIdFromDetail === "function") {
      return client.globalListIdFromDetail(detail);
    }
    if (!detail || detail.pack_context) {
      return null;
    }
    if (detail.classroom_id !== null && detail.classroom_id !== undefined) {
      return null;
    }
    var match = /\(lista\s+(\d+)\)(?:\s*#\d+)?\s*$/i.exec(
      String(detail.title || "").trim()
    );
    var id = match ? parseInt(match[1], 10) : NaN;
    return isFinite(id) && id > 0 ? id : null;
  }

  function isStaleGlobalDetail(detail) {
    var client = practice();
    if (client && typeof client.isStaleGlobalDetail === "function") {
      return client.isStaleGlobalDetail(detail);
    }
    if (!globalListIdFromDetail(detail)) {
      return false;
    }
    return Array.isArray(detail.clues) && detail.clues.length > 5;
  }

  function recoverStaleGlobalDetail(stale, options) {
    var listId = globalListIdFromDetail(stale);
    var client = api();
    if (
      !listId ||
      !client ||
      typeof client.generateGlobalListPuzzle !== "function"
    ) {
      return Promise.resolve(null);
    }
    return client
      .generateGlobalListPuzzle(listId)
      .then(function (fresh) {
        if (
          !fresh ||
          fresh.id === undefined ||
          fresh.id === null ||
          isStaleGlobalDetail(fresh)
        ) {
          return null;
        }
        render(fresh, { focusGrid: !!(options && options.focusGrid) });
        ensurePuzzleOption(fresh.id);
        if (puzzleSelect) {
          puzzleSelect.value = String(fresh.id);
        }
        return fresh;
      })
      .catch(function () {
        return null;
      });
  }

  function progressKey(detail) {
    if (detail && detail.pack_context) {
      return (
        "pack:" +
        String(detail.pack_context.packId || detail.pack_context.pack_id || "") +
        ":" +
        String(detail.pack_context.blockId || detail.pack_context.block_id || "") +
        ":" +
        String(detail.pack_context.miniId || detail.pack_context.mini_id || "")
      );
    }
    return key(detail && detail.id !== undefined ? detail.id : state.puzzleId);
  }

  function recordFor(detail) {
    var client = practice();
    if (client && typeof client.snapshotFor === "function") {
      return client.snapshotFor(detail);
    }
    var store = storage();
    return store && typeof store.getPuzzleProgress === "function"
      ? store.getPuzzleProgress(progressKey(detail))
      : {};
  }

  function playAmbient(method) {
    var ambient = window.CruciAmbientAudio;
    if (!ambient || typeof ambient[method] !== "function") {
      return;
    }
    try {
      ambient[method]();
    } catch (error) {
      return;
    }
  }

  function key(id) {
    return String(id);
  }

  function registerHintUse(clueKey) {
    var active = String(clueKey || state.activeClueKey || "");
    if (!active) {
      return;
    }
    state.hintsByWord[active] = (Number(state.hintsByWord[active]) || 0) + 1;
  }

  function hintTotal() {
    return Object.keys(state.hintsByWord).reduce(function (sum, clueKey) {
      return sum + (Number(state.hintsByWord[clueKey]) || 0);
    }, 0);
  }

  function elapsedSeconds() {
    if (!state.startedAt) {
      return 0;
    }
    return Math.max(0, Math.floor((Date.now() - state.startedAt) / 1000));
  }

  function summaryMetadata() {
    var detail = state.detail || {};
    return {
      level: detail.cefr_level || "",
      title: detail.title || "",
      hintsUsed: hintTotal(),
      elapsedSeconds: elapsedSeconds()
    };
  }

  function learnedWords(correctWords) {
    var answers = getAnswers();
    return (Array.isArray(correctWords) ? correctWords : [])
      .map(function (clueKey) {
        return {
          clueKey: String(clueKey),
          word: String(answers[clueKey] || "").trim().toUpperCase()
        };
      })
      .filter(function (item) {
        return item.word.length > 0;
      });
  }

  function computeSummary(result) {
    var answers = getAnswers();
    var total = result.total_words || (state.detail ? state.detail.clues.length : 0);
    var calculator = window.CruciAchievementCalculator;
    var summary;
    if (calculator && typeof calculator.calculate === "function") {
      summary = calculator.calculate({
        correctWords: result.correct_words || [],
        totalWords: total,
        answers: answers,
        hintsByWord: state.hintsByWord
      });
    } else {
      var words = learnedWords(result.correct_words);
      summary = {
        totalPoints: words.length * 100,
        correctWords: words.length,
        totalWords: total,
        words: words,
        message: "¡Qué trabajo tan bonito! Estas palabras ya están contigo."
      };
    }
    var metadata = summaryMetadata();
    summary.level = metadata.level;
    summary.title = metadata.title;
    summary.hintsUsed = metadata.hintsUsed;
    summary.elapsedSeconds = metadata.elapsedSeconds;
    return summary;
  }

  function buildSyncPayload(summary) {
    var answers = getAnswers();
    var words = summary && Array.isArray(summary.words)
      ? summary.words.map(function (item) {
          return {
            clueKey: String(item.clueKey || ""),
            word: String(item.word || "").toUpperCase(),
            hintsUsed: Number(item.hintsUsed) || 0,
            points: Number(item.points) || 0
          };
        })
      : Object.keys(answers)
          .map(function (clueKey) {
            return {
              clueKey: clueKey,
              word: String(answers[clueKey] || "").trim().toUpperCase(),
              hintsUsed: Number(state.hintsByWord[clueKey]) || 0,
              points: 0
            };
          })
          .filter(function (item) {
            return item.word.length > 0;
          });
    return {
      puzzleId: state.puzzleId,
      achievementScore: summary ? Number(summary.totalPoints) || 0 : 0,
      achievement: summary || null,
      learnedWords: words,
      hintMetrics: {
        totalHints: hintTotal(),
        byWord: Object.assign({}, state.hintsByWord)
      },
      answers: answers,
      hintsByWord: Object.assign({}, state.hintsByWord),
      backendPayload: {
        answers: answers,
        power_mode_used: false,
        hints_used: hintTotal()
      }
    };
  }

  function persistSummary(summary) {
    if (state.mode === "pack") {
      return Promise.resolve(null);
    }
    var sync = window.CruciProgressSync;
    if (!sync || typeof sync.syncCompletion !== "function") {
      return Promise.resolve(null);
    }
    var promise = sync.syncCompletion(buildSyncPayload(summary));
    if (promise && typeof promise.catch === "function") {
      promise.catch(function () {
        return null;
      });
    }
    return promise;
  }

  function telemetryGame() {
    if (!state.detail) {
      return null;
    }
    var ctx = state.detail.pack_context || {};
    var total = (state.detail.clues && state.detail.clues.length) || 0;
    return {
      level: state.detail.cefr_level || "",
      pack_id: ctx.packId || ctx.pack_id || "",
      block_id: ctx.blockId || ctx.block_id || "",
      mini_id: ctx.miniId || ctx.mini_id || "",
      puzzle_id: state.mode === "pack" ? null : state.puzzleId,
      classroom_id: state.detail.classroom_id || null,
      words_total: total,
      words_solved: null
    };
  }

  function trackGameStart() {
    var t = window.CruciTelemetry;
    var data = telemetryGame();
    if (!t || typeof t.trackGameStart !== "function" || !data) {
      return;
    }
    t.trackGameStart(data);
  }

  function trackGameComplete(result) {
    var t = window.CruciTelemetry;
    var data = telemetryGame();
    if (!t || typeof t.trackGameComplete !== "function" || !data) {
      return;
    }
    data.words_total = (result && result.total_words) || data.words_total || 0;
    data.words_solved = (result && result.score) || data.words_total || 0;
    data.duration_seconds = elapsedSeconds();
    t.trackGameComplete(data);
  }

  function trackGameAbandon() {
    var t = window.CruciTelemetry;
    var data = telemetryGame();
    if (!t || typeof t.trackGameAbandon !== "function" || !data) {
      return;
    }
    var answers = getAnswers();
    var solved = 0;
    Object.keys(answers || {}).forEach(function (k) {
      if (String(answers[k] || "").trim().length > 0) {
        solved += 1;
      }
    });
    data.words_solved = solved;
    data.duration_seconds = elapsedSeconds();
    t.trackGameAbandon(data);
  }

  function showSummaryIfNeeded(result) {
    if (!result || result.completed !== true || state.summaryShown) {
      return;
    }
    state.summaryShown = true;
    var summary = computeSummary(result);
    persistSummary(summary);
    trackGameComplete(result);
    var panel = window.CruciPostGameSummary;
    if (panel && typeof panel.open === "function") {
      panel.open(summary);
    }
  }

  function getBest(target) {
    var detail = target && typeof target === "object" ? target : null;
    var record = detail ? recordFor(detail) : {};
    if (!detail) {
      var store = storage();
      record = store ? store.getPuzzleProgress(key(target)) : {};
    }
    return Number(record.bestScore) || 0;
  }

  function rememberBest(target, score, total) {
    var previous = getBest(target);
    if (score <= previous) {
      return { best: previous, improved: false };
    }
    var snapshot = {
      bestScore: score,
      totalWords: total,
      completed: score >= total
    };
    var detail = target && typeof target === "object" ? target : null;
    var client = practice();
    if (detail && client && typeof client.saveSnapshot === "function") {
      client.saveSnapshot(detail, snapshot);
    } else {
      var store = storage();
      if (store) {
        store.saveProgress(
          progressKey(detail || { id: target }),
          snapshot
        );
      }
    }
    return { best: score, improved: true };
  }

  function showScore(best, total) {
    if (!scoreStatus) {
      return;
    }
    scoreStatus.textContent =
      "Tu mejor marca: " + best + " de " + total + " palabras.";
  }

  function setCheckStatus(message, kind) {
    if (!checkStatus) {
      return;
    }
    checkStatus.className =
      "cw-feedback" + (kind ? " cw-feedback--" + kind : "");
    checkStatus.textContent = message;
  }

  function cellAt(row, col) {
    if (!grid || typeof grid.querySelector !== "function") {
      return null;
    }
    return grid.querySelector(
      '[data-row="' + row + '"][data-col="' + col + '"]'
    );
  }

  function readLetter(cell) {
    var letter = cell.querySelector(".cw-cell__letter");
    if (letter) {
      return letter.textContent.trim();
    }
    var number = cell.querySelector(".cw-cell__number");
    if (number) {
      return cell.textContent.replace(number.textContent, "").trim();
    }
    return cell.textContent.trim();
  }

  function answerFor(placement) {
    var clue = findClue(placement.clue_key);
    var length = clue ? clue.length : 0;
    var letters = [];
    for (var index = 0; index < length; index += 1) {
      var row = placement.row + (placement.direction === "down" ? index : 0);
      var col = placement.col + (placement.direction === "across" ? index : 0);
      var cell = cellAt(row, col);
      letters.push(cell ? readLetter(cell) : "");
    }
    return letters.join("");
  }

  function getAnswers() {
    if (window.CruciNavigation && typeof window.CruciNavigation.getAnswers === "function") {
      var navigationAnswers = window.CruciNavigation.getAnswers();
      if (Object.keys(navigationAnswers).length) {
        return navigationAnswers;
      }
    }
    if (!state.detail || !state.detail.placements.length) {
      var fallback = window.CruciKeyboard ? window.CruciKeyboard.getWord() : "";
      return { "1_across": fallback };
    }
    var answers = {};
    state.detail.placements.forEach(function (placement) {
      answers[placement.clue_key] = answerFor(placement);
    });
    return answers;
  }

  function getWord() {
    if (window.CruciNavigation && typeof window.CruciNavigation.getWord === "function") {
      var navigationWord = window.CruciNavigation.getWord();
      if (navigationWord) {
        return navigationWord;
      }
    }
    var answers = getAnswers();
    var keys = Object.keys(answers);
    return keys.length ? answers[keys[0]] : "";
  }

  function findPlacement(clueKey) {
    if (!state.detail) {
      return null;
    }
    for (var index = 0; index < state.detail.placements.length; index += 1) {
      if (state.detail.placements[index].clue_key === clueKey) {
        return state.detail.placements[index];
      }
    }
    return null;
  }

  function findClue(clueKey) {
    if (!state.detail) {
      return null;
    }
    for (var index = 0; index < state.detail.clues.length; index += 1) {
      var item = state.detail.clues[index];
      if (item.number + "_" + item.direction === clueKey) {
        return item;
      }
    }
    return null;
  }

  function findEntry(clueKey) {
    var entries =
      state.detail && Array.isArray(state.detail.entries) ? state.detail.entries : [];
    for (var index = 0; index < entries.length; index += 1) {
      var entry = entries[index];
      if (entry.number + "_" + entry.direction === clueKey) {
        return entry;
      }
    }
    return null;
  }

  function normalizedPart(value) {
    return String(value || "")
      .trim()
      .replace(/[.!?]+$/, "");
  }

  function comparisonText(value) {
    return String(value || "")
      .normalize("NFD")
      .replace(/[\u0300-\u036f]/g, "")
      .toLowerCase()
      .replace(/[^a-z0-9]+/g, " ")
      .trim();
  }

  function sameText(left, right) {
    var normalizedLeft = comparisonText(left);
    return normalizedLeft.length > 0 && normalizedLeft === comparisonText(right);
  }

  function clueDefinition(item) {
    if (!item) {
      return "";
    }
    return normalizedPart(
      item.definition || item.definition_en || item.clue_text || ""
    );
  }

  function clueHintText(item) {
    if (!item) {
      return "";
    }
    var definition = clueDefinition(item);
    var hint = normalizedPart(item.hint || item.synonym_hint || item.static_hint);
    if (hint && !sameText(hint, definition)) {
      return hint;
    }
    return "";
  }

  function selectedHint(item, options) {
    if (!item) {
      return null;
    }
    var hint = clueHintText(item);
    if (hint) {
      var label = sameText(hint, normalizedPart(item.synonym_hint)) ? "Sinónimo" : "Pista";
      return { label: label, text: hint };
    }
    var config = options || {};
    var resolved = {
      example: normalizedPart(
        config.example !== undefined ? config.example : item.example
      )
    };
    if (resolved.example && !sameText(resolved.example, clueDefinition(item))) {
      return { label: "Ejemplo", text: resolved.example };
    }
    return null;
  }

  function speechText(item) {
    var definition = clueDefinition(item);
    return definition ? definition + "." : "";
  }

  function resetHint() {
    if (clueExample) {
      clueExample.textContent = "";
      clueExample.hidden = true;
    }
    if (hintButton) {
      hintButton.disabled = false;
      hintButton.setAttribute("aria-expanded", "false");
      hintButton.textContent = "PEDIR PISTA";
    }
    if (cluePanel) {
      cluePanel.hidden = true;
    }
  }

  function hintMessage(item, options) {
    var help = selectedHint(item, options);
    if (help) {
      return help.label + ": " + help.text;
    }
    if (!item) {
      return "";
    }
    return "No hay pista para la palabra.";
  }

  function showHint() {
    if (hintButton && hintButton.getAttribute("aria-expanded") === "true") {
      return;
    }
    var item = findClue(state.activeClueKey);
    var example = clue
      ? normalizedPart(clue.getAttribute("data-clue-example"))
      : "";
    var message = hintMessage(item, { example: example });
    if (!message) {
      return;
    }

    if (cluePanel) {
      cluePanel.hidden = false;
    }
    if (clueExample) {
      clueExample.textContent = message;
      clueExample.hidden = false;
    }

    if (hintButton) {
      hintButton.setAttribute("aria-expanded", "true");
      hintButton.textContent = "PEDIR PISTA";
    }

    registerHintUse(
      state.activeClueKey || (clue ? clue.getAttribute("data-clue-key") : "")
    );
  }

  function scrollActiveClue() {
    if (!clueList || typeof clueList.querySelector !== "function") {
      return;
    }
    var active = clueList.querySelector(".cw-clue--active");
    if (!active) {
      return;
    }
    if (
      typeof clueList.scrollWidth !== "number" ||
      typeof clueList.clientWidth !== "number" ||
      clueList.scrollWidth <= clueList.clientWidth
    ) {
      return;
    }
    if (
      typeof clueList.getBoundingClientRect !== "function" ||
      typeof active.getBoundingClientRect !== "function"
    ) {
      return;
    }
    var listRect = clueList.getBoundingClientRect();
    var itemRect = active.getBoundingClientRect();
    var target = Math.max(0, clueList.scrollLeft + itemRect.left - listRect.left);
    var reduceMotion =
      typeof window.matchMedia === "function" &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (typeof clueList.scrollTo === "function") {
      clueList.scrollTo({
        left: target,
        behavior: reduceMotion ? "auto" : "smooth"
      });
      return;
    }
    clueList.scrollLeft = target;
  }

  function setClue(clueKey, focus) {
    var item = findClue(clueKey);
    if (!item) {
      return;
    }
    state.activeClueKey = String(clueKey);
    var definition = clueDefinition(item);
    var hint = clueHintText(item);
    var example = normalizedPart(item.example);
    if (clue) {
      clue.setAttribute("data-clue-text", definition);
      clue.setAttribute("data-clue-definition", definition);
      clue.setAttribute("data-clue-synonym", normalizedPart(item.synonym_hint));
      clue.setAttribute("data-clue-hint-text", hint);
      clue.setAttribute("data-clue-example", example);
      clue.setAttribute("data-clue-audio-text", speechText(item));
      clue.setAttribute("data-clue-key", state.activeClueKey);
    }
    if (clueNumber) {
      clueNumber.textContent =
        "Pista " + item.number + " · definición y ayuda en inglés";
    }
    if (clueCopy) {
      clueCopy.textContent = definition;
    }
    resetHint();
    if (clueList) {
      Array.prototype.forEach.call(
        clueList.querySelectorAll("[data-focus-clue]"),
        function (button) {
          button.classList.toggle(
            "cw-clue--active",
            button.getAttribute("data-focus-clue") === clueKey
          );
        }
      );
      scrollActiveClue();
    }
    if (focus) {
      if (window.CruciNavigation && typeof window.CruciNavigation.selectClue === "function") {
        window.CruciNavigation.selectClue(clueKey);
        return;
      }
      var placement = findPlacement(clueKey);
      var cell = placement ? cellAt(placement.row, placement.col) : null;
      var index = cell ? parseInt(cell.getAttribute("data-cell-index"), 10) : 0;
      if (window.CruciKeyboard) {
        window.CruciKeyboard.focusCell(index || 0);
      }
    }
  }

  function markLetters(result) {
    var states = {};
    Object.keys(result.letters || {}).forEach(function (clueKey) {
      var placement = findPlacement(clueKey);
      if (!placement) {
        return;
      }
      result.letters[clueKey].forEach(function (correct, index) {
        var row = placement.row + (placement.direction === "down" ? index : 0);
        var col = placement.col + (placement.direction === "across" ? index : 0);
        var keyPosition = row + ":" + col;
        states[keyPosition] = states[keyPosition] || correct;
      });
    });

    if (!grid) {
      return;
    }
    Array.prototype.forEach.call(
      grid.querySelectorAll("[data-cell-index]"),
      function (cell) {
        cell.classList.remove("cw-cell--correct", "cw-cell--review", "cw-cell--attention");
        if (!readLetter(cell)) {
          return;
        }
        var position = cell.getAttribute("data-row") + ":" + cell.getAttribute("data-col");
        if (states[position] === true) {
          cell.classList.add("cw-cell--correct");
        } else if (states[position] === false) {
          cell.classList.add("cw-cell--review");
        }
      }
    );
  }

  function markClues(result) {
    if (!clueList) {
      return;
    }
    var correct = result.correct_words || [];
    var review = result.incorrect_words || [];
    var answers = getAnswers();
    Array.prototype.forEach.call(
      clueList.querySelectorAll("[data-focus-clue]"),
      function (button) {
        var clueKey = button.getAttribute("data-focus-clue");
        button.classList.remove("cw-clue--correct", "cw-clue--review", "cw-clue--attention");
        if (correct.indexOf(clueKey) >= 0) {
          button.classList.add("cw-clue--correct");
        } else if (review.indexOf(clueKey) >= 0 && answers[clueKey] && answers[clueKey].length) {
          button.classList.add("cw-clue--review");
        }
      }
    );
  }

  function clearFeedback() {
    if (grid) {
      Array.prototype.forEach.call(
        grid.querySelectorAll("[data-cell-index]"),
        function (cell) {
          cell.classList.remove("cw-cell--correct", "cw-cell--review", "cw-cell--attention");
        }
      );
    }
    if (clueList) {
      Array.prototype.forEach.call(
        clueList.querySelectorAll("[data-focus-clue]"),
        function (button) {
          button.classList.remove("cw-clue--correct", "cw-clue--review", "cw-clue--attention");
        }
      );
    }
    setCheckStatus(neutralStatus);
  }

  function applyCheck(result) {
    if (!result) {
      return;
    }
    markLetters(result);
    markClues(result);
    var total = result.total_words || (state.detail ? state.detail.clues.length : 0);
    var record = rememberBest(state.detail || state.puzzleId, result.score || 0, total);
    showScore(record.best, total);
    scheduleSnapshot();
    var kind = result.completed ? "success" : result.score ? "review" : "";
    setCheckStatus(result.message, kind);
    if (result.completed === true && !state.completionPlayed) {
      state.completionPlayed = true;
      playAmbient("playCompletion");
    }
    showSummaryIfNeeded(result);
  }

  function checkNow() {
    playAmbient("unlock");
    if (!navigator.onLine) {
      setCheckStatus("Sin conexión; tus letras se guardan para más tarde.", "review");
      return Promise.resolve(null);
    }
    if (!api() || typeof api().checkAnswers !== "function") {
      return Promise.resolve(null);
    }
    var answers = getAnswers();
    if (!Object.keys(answers).some(function (clueKey) {
      return answers[clueKey].length > 0;
    })) {
      setCheckStatus(neutralStatus);
      return Promise.resolve(null);
    }
    var check;
    if (state.mode === "pack" && state.packContext) {
      if (typeof api().checkPackMini !== "function") {
        return Promise.resolve(null);
      }
      check = api().checkPackMini(
        state.packContext.packId,
        state.packContext.blockId,
        state.packContext.miniId,
        answers
      );
    } else {
      check = api().checkAnswers(state.puzzleId, answers);
    }
    return check
      .then(function (result) {
        applyCheck(result);
        return result;
      })
      .catch(function () {
        setCheckStatus("No se pudo verificar ahora; sigue escribiendo cuando quieras.", "review");
        return null;
      });
  }

  function renderClues(detail) {
    if (!clueList) {
      return;
    }
    clueList.innerHTML = "";
    detail.clues.forEach(function (item) {
      var listItem = document.createElement("li");
      var button = document.createElement("button");
      var label = document.createElement("strong");
      button.type = "button";
      button.className = "cw-clue";
      button.setAttribute("data-focus-clue", item.number + "_" + item.direction);
      var directionLabel = item.direction === "across" ? "HORIZONTAL" : "VERTICAL";
      label.textContent = item.number + " · " + directionLabel;
      button.appendChild(label);
      button.appendChild(document.createTextNode(" " + (clueDefinition(item) || "")));
      listItem.appendChild(button);
      clueList.appendChild(listItem);
    });
  }

  function writeLetter(cell, value) {
    if (!cell) {
      return;
    }
    var letter =
      typeof cell.querySelector === "function"
        ? cell.querySelector(".cw-cell__letter")
        : null;
    if (letter) {
      letter.textContent = String(value || "");
      return;
    }
    cell.textContent = String(value || "");
  }

  function collectLetters() {
    var letters = {};
    if (!grid || typeof grid.querySelectorAll !== "function") {
      return letters;
    }
    Array.prototype.forEach.call(
      grid.querySelectorAll("[data-cell-index]"),
      function (cell) {
        var value = String(readLetter(cell) || "").toUpperCase();
        if (!value) {
          return;
        }
        letters[cell.getAttribute("data-row") + ":" + cell.getAttribute("data-col")] = value;
      }
    );
    return letters;
  }

  function restoreSnapshot(detail) {
    var record = recordFor(detail);
    if (!record || typeof record !== "object") {
      return;
    }
    var letters = record.letters && typeof record.letters === "object"
      ? record.letters
      : {};
    Object.keys(letters).forEach(function (position) {
      var parts = position.split(":");
      var cell = cellAt(parseInt(parts[0], 10), parseInt(parts[1], 10));
      writeLetter(cell, letters[position]);
    });
    state.hintsByWord =
      record.hintsByWord && typeof record.hintsByWord === "object"
        ? Object.assign({}, record.hintsByWord)
        : {};
    if (record.startedAt) {
      state.startedAt = Number(record.startedAt) || state.startedAt;
    }
    if (record.activeClueKey) {
      state.activeClueKey = String(record.activeClueKey);
    }
    if (record.completed === true) {
      state.completionPlayed = true;
    }
  }

  var snapshotTimer = null;

  function saveSnapshotNow() {
    if (!state.detail) {
      return null;
    }
    var record = {
      letters: collectLetters(),
      answers: getAnswers(),
      hintsByWord: Object.assign({}, state.hintsByWord),
      bestScore: getBest(state.detail),
      totalWords: state.detail.clues ? state.detail.clues.length : 0,
      completed: state.completionPlayed === true,
      startedAt: state.startedAt,
      activeClueKey: state.activeClueKey,
      detail: state.detail,
      source: state.mode === "pack" ? "packs" : "puzzles",
      level: state.detail.cefr_level || "",
      updated_at: new Date().toISOString()
    };
    var client = practice();
    if (client && typeof client.saveSnapshot === "function") {
      return client.saveSnapshot(state.detail, record);
    }
    var store = storage();
    if (store && typeof store.saveProgress === "function") {
      return store.saveProgress(progressKey(state.detail), record);
    }
    return null;
  }

  function scheduleSnapshot() {
    if (typeof window.setTimeout !== "function") {
      return;
    }
    if (snapshotTimer) {
      window.clearTimeout(snapshotTimer);
    }
    snapshotTimer = window.setTimeout(function () {
      snapshotTimer = null;
      saveSnapshotNow();
    }, 400);
  }

  function render(detail, options) {
    if (!grid || !detail || !detail.grid_size) {
      return;
    }
    var engine = window.CruciGridEngine;
    if (!engine) {
      return;
    }
    if (state.detail && !state.summaryShown) {
      trackGameAbandon();
    }
    var config = options || {};
    var isPack = !!detail.pack_context;
    var model = engine.buildGridModel(detail);
    state.detail = detail;
    state.puzzleId = detail.id;
    state.mode = isPack ? "pack" : "puzzle";
    state.packContext = isPack ? detail.pack_context : null;
    state.completionPlayed = false;
    state.summaryShown = false;
    state.activeClueKey = "";
    state.hintsByWord = {};
    state.startedAt = Date.now();
    board.setAttribute("data-puzzle-id", String(detail.id));
    grid.style.setProperty("--cw-grid-cols", String(detail.grid_size.cols));
    engine.renderGrid(grid, model);
    restoreSnapshot(detail);

    if (window.CruciWordContext) {
      window.CruciWordContext.render(detail);
    }

    renderClues(detail);
    showScore(getBest(detail), detail.clues.length);
    setCheckStatus(neutralStatus);
    if (cluePanel) {
      cluePanel.hidden = true;
    }
    if (detail.clues.length) {
      var initialClueKey = state.activeClueKey;
      if (!findClue(initialClueKey)) {
        initialClueKey =
          detail.clues[0].number + "_" + detail.clues[0].direction;
      }
      setClue(initialClueKey, false);
    }
    var client = practice();
    if (client && typeof client.saveSelection === "function") {
      client.saveSelection(client.selectionFromDetail(detail));
    }
    board.dispatchEvent(
      new CustomEvent("cruciword:gridchange", { detail: { model: model } })
    );
    if (window.CruciKeyboard && typeof window.CruciKeyboard.refresh === "function") {
      window.CruciKeyboard.refresh();
    }
    if (config.focusGrid) {
      if (
        window.CruciNavigation &&
        typeof window.CruciNavigation.selectClue === "function" &&
        state.activeClueKey
      ) {
        window.CruciNavigation.selectClue(state.activeClueKey);
      } else if (
        window.CruciKeyboard &&
        typeof window.CruciKeyboard.focusCell === "function"
      ) {
        window.CruciKeyboard.focusCell(0);
      }
    }
    trackGameStart();
  }

  function loadPackMini(mini, context) {
    if (!mini || !mini.mini_id || !context) {
      return null;
    }
    var packId = context.packId || context.pack_id;
    var blockId = context.blockId || context.block_id;
    if (!packId || !blockId) {
      return null;
    }
    var detail = {
      id: mini.mini_id,
      title: mini.title || "Minicrucigrama",
      cefr_level: mini.level || "A1",
      grid_size: mini.grid_size,
      blocked_cells: mini.blocked_cells || [],
      entries: mini.entries || [],
      clues: mini.clues || [],
      placements: mini.placements || [],
      pack_context: {
        packId: String(packId),
        blockId: String(blockId),
        miniId: String(mini.mini_id)
      }
    };
    render(detail, { focusGrid: true });
    return detail;
  }

  function loadPuzzle(id, options) {
    if (!api()) {
      return Promise.resolve(null);
    }
    var config = options || {};
    return api()
      .request("/api/puzzles/" + id, { auth: true })
      .then(function (result) {
        if (!result || !result.data || String(result.data.id) !== String(id)) {
          setCheckStatus("No se pudo cargar el crucigrama elegido.", "review");
          return null;
        }
        rememberPuzzle(result.data);
        if (!config.skipStaleRecovery && isStaleGlobalDetail(result.data)) {
          return recoverStaleGlobalDetail(result.data, { focusGrid: false });
        }
        render(result.data, { focusGrid: !!config.focusGrid });
        return result.data;
      })
      .catch(function () {
        var client = practice();
        var cached =
          client && typeof client.getCachedDetail === "function"
            ? client.getCachedDetail()
            : null;
        if (cached && String(cached.id) === String(id)) {
          if (!config.skipStaleRecovery && isStaleGlobalDetail(cached)) {
            return recoverStaleGlobalDetail(cached, { focusGrid: false });
          }
          rememberPuzzle(cached);
          render(cached, { focusGrid: !!config.focusGrid });
          return cached;
        }
        setCheckStatus("No se pudo cargar el crucigrama elegido.", "review");
        return null;
      });
  }

  function loadCachedDetail() {
    var client = practice();
    var cached =
      client && typeof client.getCachedDetail === "function"
        ? client.getCachedDetail()
        : null;
    if (cached) {
      render(cached, { focusGrid: false });
      return cached;
    }
    return null;
  }

  function listKeyFromText(text) {
    var match = String(text || "").match(/\(lista\s+(\d+)\)/i);
    return match ? "lista:" + match[1] : "";
  }

  function puzzleListKey(puzzle) {
    if (!puzzle) {
      return "";
    }
    if (puzzle.word_list_id !== undefined && puzzle.word_list_id !== null) {
      return "lista:" + String(puzzle.word_list_id);
    }
    return listKeyFromText(puzzle.title);
  }

  function optionListKey(option) {
    return (
      option.getAttribute("data-list-key") ||
      listKeyFromText(option.textContent) ||
      puzzleListKey(findById(state.puzzles, option.value))
    );
  }

  function findById(items, id) {
    var list = Array.isArray(items) ? items : [];
    for (var index = 0; index < list.length; index += 1) {
      if (String(list[index].id) === String(id)) {
        return list[index];
      }
    }
    return null;
  }

  function rememberPuzzle(detail) {
    if (!detail || detail.id === undefined || detail.id === null) {
      return;
    }
    if (!findById(state.puzzles, detail.id)) {
      state.puzzles.push({
        id: detail.id,
        title: detail.title || "CRUCIGRAMA",
        cefr_level: detail.cefr_level || "",
        classroom_id: detail.classroom_id
      });
    }
  }

  function uniquePuzzles(list, preferredId) {
    var order = [];
    var groups = {};
    list
      .filter(function (puzzle) {
        return !puzzleListKey(puzzle);
      })
      .forEach(function (puzzle) {
        order.push({ key: "", puzzle: puzzle });
      });
    return order.map(function (entry) {
      return entry.puzzle || entry.items[0];
    });
  }

  function ensurePuzzleOption(id) {
    if (!puzzleSelect) {
      return;
    }
    var target = String(id);
    var targetPuzzle = findById(state.puzzles, target);
    if (puzzleListKey(targetPuzzle)) {
      return;
    }
    var cached = null;
    var client = practice();
    if (client && typeof client.getCachedDetail === "function") {
      cached = client.getCachedDetail();
    }
    if (!targetPuzzle && cached && String(cached.id) === target) {
      targetPuzzle = cached;
    }
    var key = puzzleListKey(targetPuzzle) || listKeyFromText(targetPuzzle && targetPuzzle.title);
    Array.prototype.slice.call(puzzleSelect.options).forEach(function (option) {
      if (String(option.value) !== target && key && optionListKey(option) === key) {
        puzzleSelect.removeChild(option);
      }
    });
    var exists = Array.prototype.some.call(puzzleSelect.options, function (option) {
      return String(option.value) === target;
    });
    if (exists) {
      var existing = findById(state.puzzles, target) || cached;
      var existingOption = null;
      Array.prototype.some.call(puzzleSelect.options, function (option) {
        if (String(option.value) === target) {
          existingOption = option;
          return true;
        }
        return false;
      });
      if (existingOption) {
        existingOption.textContent =
          existing && existing.title
            ? String(existing.title) + " · " + String(existing.cefr_level || "")
            : "CRUCIGRAMA";
        if (key) {
          existingOption.setAttribute("data-list-key", key);
        }
      }
      puzzleSelect.value = target;
      return;
    }
    var option = document.createElement("option");
    option.value = target;
    option.textContent =
      targetPuzzle && targetPuzzle.title
        ? String(targetPuzzle.title) + " · " + String(targetPuzzle.cefr_level || "")
        : "CRUCIGRAMA";
    if (key) {
      option.setAttribute("data-list-key", key);
    }
    puzzleSelect.appendChild(option);
    puzzleSelect.value = target;
  }

  function fillPuzzleSelect(level) {
    if (!puzzleSelect) {
      return null;
    }
    var previous = puzzleSelect.value.indexOf("list:") === 0 ? "" : puzzleSelect.value;
    var list = uniquePuzzles(
      state.puzzles.filter(function (puzzle) {
        return !level || puzzle.cefr_level === level;
      }),
      previous
    );
    if (previous && !findById(list, previous)) {
      rememberPuzzle({ id: previous, title: puzzleSelect.options[puzzleSelect.selectedIndex]
        ? puzzleSelect.options[puzzleSelect.selectedIndex].textContent
        : "CRUCIGRAMA", cefr_level: level });
      list.push(findById(state.puzzles, previous));
    }
    puzzleSelect.innerHTML = "";
    list.forEach(function (puzzle) {
      if (!puzzle) {
        return;
      }
      var option = document.createElement("option");
      option.value = String(puzzle.id);
      option.textContent = String(puzzle.title || "CRUCIGRAMA") + " · " + String(puzzle.cefr_level || "");
      var key = puzzleListKey(puzzle);
      if (key) {
        option.setAttribute("data-list-key", key);
      }
      puzzleSelect.appendChild(option);
    });
    if (!list.length) {
      return null;
    }
    var selected = findById(list, previous) ? previous : String(list[0].id);
    puzzleSelect.value = selected;
    return selected;
  }

  function applyProgress(result) {
    if (!result) {
      return;
    }
    var total = result.total_words || (state.detail ? state.detail.clues.length : 0);
    var local = getBest(state.detail || state.puzzleId);
    var best = Math.max(local, Number(result.best_score) || 0);
    showScore(best, total);
    setCheckStatus(result.message, result.completed ? "success" : "review");
    scheduleSnapshot();
    if (result.completed === true && !state.completionPlayed) {
      state.completionPlayed = true;
      playAmbient("playCompletion");
    }
    showSummaryIfNeeded(result);
  }

  function restoreSavedSelection() {
    var client = practice();
    if (!client || typeof client.current !== "function") {
      return false;
    }
    var saved = client.current();
    if (!saved || saved.source === "packs" || !saved.puzzle_id) {
      return false;
    }
    if (levelSelect && saved.level) {
      levelSelect.value = saved.level;
    }
    if (puzzleSelect) {
      puzzleSelect.value = String(saved.puzzle_id);
    }
    state.puzzleId = parseInt(saved.puzzle_id, 10) || state.puzzleId;
    loadPuzzle(saved.puzzle_id);
    return true;
  }

  function wire() {
    board.addEventListener("cruciword:boardchange", function () {
      clearFeedback();
      scheduleSnapshot();
    });
    if (typeof document !== "undefined" && typeof document.addEventListener === "function") {
      document.addEventListener("cruciword:hintused", function (event) {
        registerHintUse(event && event.detail ? event.detail.clueKey : "");
        scheduleSnapshot();
      });
      document.addEventListener("cruciword:practicerestored", function () {
        restoreSavedSelection();
      });
      document.addEventListener("cruciword:practicescopechange", function () {
        restoreSavedSelection();
      });
      document.addEventListener("visibilitychange", function () {
        if (document.visibilityState === "hidden") {
          saveSnapshotNow();
        }
      });
    }
    if (typeof window.addEventListener === "function") {
      window.addEventListener("pagehide", function () {
        saveSnapshotNow();
      });
    }

    if (hintButton) {
      hintButton.addEventListener("click", showHint);
    }

    if (puzzleSelect) {
      puzzleSelect.addEventListener("change", function () {
        if (puzzleSelect.value.indexOf("list:") === 0) {
          return;
        }
        loadPuzzle(puzzleSelect.value);
      });
    }
    if (levelSelect) {
      levelSelect.addEventListener("change", function () {
        var selected = fillPuzzleSelect(levelSelect.value);
        if (selected) {
          loadPuzzle(selected);
        }
      });
    }
    if (clueList) {
      clueList.addEventListener("click", function (event) {
        var target = event.target;
        if (!target || typeof target.closest !== "function") {
          return;
        }
        var button = target.closest("[data-focus-clue]");
        if (!button) {
          return;
        }
        var clueKey = button.getAttribute("data-focus-clue");
        setClue(clueKey, true);
        registerHintUse(clueKey);
        playAmbient("playClueClick");
      });
    }
  }

  function init() {
    wire();
    var client = practice();
    var saved =
      client && typeof client.current === "function" ? client.current() : null;
    if (saved && saved.source !== "packs") {
      if (levelSelect && saved.level) {
        levelSelect.value = saved.level;
      }
      if (puzzleSelect && saved.puzzle_id) {
        puzzleSelect.value = String(saved.puzzle_id);
      }
      state.puzzleId = parseInt(saved.puzzle_id, 10) || state.puzzleId;
    }
    var loader = api() && typeof api().loadPuzzles === "function"
      ? api().loadPuzzles()
      : Promise.resolve([]);
    loader
      .then(function (list) {
        state.puzzles = Array.isArray(list) ? list : [];
        var level = levelSelect ? levelSelect.value : "";
        var selected = fillPuzzleSelect(level);
        if (saved && saved.source === "packs") {
          return null;
        }
        if (saved && saved.puzzle_id) {
          ensurePuzzleOption(saved.puzzle_id);
          if (puzzleSelect) {
            puzzleSelect.value = String(saved.puzzle_id);
          }
          return loadPuzzle(saved.puzzle_id);
        }
        return loadPuzzle(selected || String(state.puzzleId));
      })
      .catch(function () {
        return null;
      });
  }

  window.CruciBoard = {
    getAnswers: getAnswers,
    getWord: getWord,
    getPuzzleId: function () {
      return state.puzzleId;
    },
    getMode: function () {
      return state.mode;
    },
    getPackContext: function () {
      return state.packContext ? Object.assign({}, state.packContext) : null;
    },
    getHintCounts: function () {
      return Object.assign({}, state.hintsByWord);
    },
    buildSyncPayload: buildSyncPayload,
    setClue: setClue,
    applyProgress: applyProgress,
    checkNow: checkNow,
    loadPuzzle: loadPuzzle,
    refreshPuzzleSelect: function () {
      return fillPuzzleSelect(levelSelect ? levelSelect.value : "");
    },
    loadPackMini: loadPackMini,
    loadCachedDetail: loadCachedDetail,
    scrollActiveClue: scrollActiveClue,
    hintMessage: hintMessage
  };

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }
}());
