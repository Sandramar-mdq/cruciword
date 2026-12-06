(function (root, factory) {
  "use strict";

  var api = factory(root);
  if (typeof module === "object" && module.exports) {
    module.exports = api;
  }
  if (root) {
    root.CruciPostGameSummary = api;
  }
})(typeof globalThis !== "undefined" ? globalThis : this, function (root) {
  "use strict";

  var state = {
    words: [],
    lastFocused: null,
    meta: {
      level: "",
      title: "",
      hintsUsed: 0,
      elapsedSeconds: 0
    }
  };

  function doc(target) {
    var current = target || root || {};
    return current.document || null;
  }

  function find(target, selector) {
    var document = doc(target);
    return document && typeof document.querySelector === "function"
      ? document.querySelector(selector)
      : null;
  }

  function speech(target) {
    var current = target || root || {};
    return current.CruciLocalSpeech || null;
  }

  function viewsOf(target) {
    var current = target || root || {};
    return (
      current.CruciViews ||
      (current.window && current.window.CruciViews) ||
      null
    );
  }

  function spokenWord(item) {
    if (typeof item === "string") {
      return item.trim();
    }
    return String(item && item.word ? item.word : "").trim();
  }

  function stopSpeech(target) {
    var service = speech(target);
    if (service && typeof service.stop === "function") {
      service.stop();
    }
  }

  function stopAllAudio(target) {
    stopSpeech(target);
    var current = target || root || {};
    var audio = current.CruciAudio || (current.window && current.window.CruciAudio);
    if (audio && typeof audio.stop === "function") {
      try {
        audio.stop();
      } catch (error) {
        return;
      }
    }
  }

  function navigatorOf(target) {
    var current = target || root || {};
    return current.navigator || (current.window && current.window.navigator) || null;
  }

  function locationOf(target) {
    var current = target || root || {};
    return current.location || (current.window && current.window.location) || null;
  }

  function pad2(value) {
    var number = Math.max(0, Math.floor(Number(value) || 0));
    return (number < 10 ? "0" : "") + number;
  }

  function formatTime(seconds) {
    var total = Math.max(0, Math.floor(Number(seconds) || 0));
    return pad2(Math.floor(total / 60)) + ":" + pad2(total % 60);
  }

  function appUrl(target) {
    var location = locationOf(target);
    return location && typeof location.origin === "string" ? location.origin : "";
  }

  function levelValue() {
    return String(state.meta.level || "").trim();
  }

  function titleValue() {
    return String(state.meta.title || "").trim();
  }

  function hintsValue() {
    return Math.max(0, Math.floor(Number(state.meta.hintsUsed) || 0));
  }

  function inviteText(target) {
    return (
      "¿Podés salir a jugar un rato? 🚪\n" +
      "Entrá a despejarte (y despabilar las neuronas 🧠⚡), es gratis:\n\n" +
      "🧩 Nivel " +
      levelValue() +
      "\n⏱️ Tiempo: " +
      formatTime(state.meta.elapsedSeconds) +
      " | 💡 Pistas: " +
      hintsValue() +
      "\n\n" +
      appUrl(target)
    );
  }

  function storyText(target) {
    return (
      "¡Salí a jugar y lo pasé re lindo!\n" +
      "Resolví el CruciWord. Me entretiene, voy fijando palabras en inglés y de paso muevo un poco las neuronas. 🧠⚡\n\n" +
      "🧩 Nivel " +
      (titleValue() || levelValue()) +
      "\n⏱️ Tiempo: " +
      formatTime(state.meta.elapsedSeconds) +
      " | 💡 Pistas usadas: " +
      hintsValue() +
      "\n\nSi quieren despejarse un rato y mover la cabeza, pasen por acá, es gratis: " +
      appUrl(target)
    );
  }

  function hideFallback(target) {
    var area = find(target, "[data-share-fallback]");
    if (!area) {
      return;
    }
    area.value = "";
    if ("hidden" in area) {
      area.hidden = true;
    }
    if (typeof area.setAttribute === "function") {
      area.setAttribute("hidden", "");
    }
  }

  function showFallback(text, target) {
    var area = find(target, "[data-share-fallback]");
    if (area) {
      area.value = text;
      if ("hidden" in area) {
        area.hidden = false;
      }
      if (typeof area.removeAttribute === "function") {
        area.removeAttribute("hidden");
      }
      if (typeof area.focus === "function") {
        area.focus();
      }
      if (typeof area.select === "function") {
        area.select();
      }
      if (typeof area.setSelectionRange === "function") {
        try {
          area.setSelectionRange(0, area.value.length);
        } catch (error) {
          area.setSelectionRange(0, text.length);
        }
      }
    }
    setStatus(
      "No pudimos copiar automáticamente. Seleccioná el texto y compartilo a mano.",
      target
    );
    return false;
  }

  function copyText(text, target) {
    var nav = navigatorOf(target);
    if (
      nav &&
      nav.clipboard &&
      typeof nav.clipboard.writeText === "function"
    ) {
      var pending;
      try {
        pending = nav.clipboard.writeText(text);
      } catch (error) {
        return showFallback(text, target);
      }
      if (pending && typeof pending.then === "function") {
        pending.then(
          function () {
            setStatus("Texto copiado. Ya podés compartirlo.", target);
          },
          function () {
            showFallback(text, target);
          }
        );
        return true;
      }
      setStatus("Texto copiado. Ya podés compartirlo.", target);
      return true;
    }
    return showFallback(text, target);
  }

  function shareInvite(target) {
    stopAllAudio(target);
    return copyText(inviteText(target), target);
  }

  function shareStory(target) {
    stopAllAudio(target);
    return copyText(storyText(target), target);
  }

  function setStatus(message, target) {
    var node = find(target, "[data-summary-status]");
    if (node) {
      node.textContent = message || "";
    }
  }

  function renderWords(words, target) {
    var list = find(target, "[data-summary-words]");
    if (!list) {
      return;
    }
    list.innerHTML = "";
    (Array.isArray(words) ? words : []).forEach(function (item) {
      var word = spokenWord(item);
      if (!word) {
        return;
      }
      var node = (doc(target) && doc(target).createElement)
        ? doc(target).createElement("li")
        : { textContent: "" };
      node.textContent = word;
      if (typeof list.appendChild === "function") {
        list.appendChild(node);
      }
    });
  }

  function isOpen(target) {
    var views = viewsOf(target);
    if (
      views &&
      typeof views.current === "function" &&
      views.current() === "resumen"
    ) {
      return true;
    }
    var dialog = find(target, "[data-summary-dialog]");
    if (!dialog) {
      return false;
    }
    if (dialog.open === true) {
      return true;
    }
    return typeof dialog.hasAttribute === "function" && dialog.hasAttribute("open");
  }

  function close(target) {
    var views = viewsOf(target);
    var dialog = find(target, "[data-summary-dialog]");
    stopSpeech(target);
    var previous = state.lastFocused;
    state.lastFocused = null;
    state.words = [];
    if (
      views &&
      typeof views.show === "function" &&
      typeof views.current === "function" &&
      views.current() === "resumen"
    ) {
      views.show("tablero");
    } else if (!dialog) {
      return false;
    } else if (typeof dialog.close === "function" && isOpen(target)) {
      dialog.close();
    } else if (typeof dialog.removeAttribute === "function") {
      dialog.removeAttribute("open");
    }
    if (previous && typeof previous.focus === "function") {
      previous.focus();
    }
    return true;
  }

  function replay(target) {
    var words = state.words
      .map(spokenWord)
      .filter(function (word) {
        return word.length > 0;
      });
    var service = speech(target);
    if (!words.length) {
      setStatus("No hay palabras para repetir en este momento.", target);
      return false;
    }
    if (!service || typeof service.speak !== "function") {
      setStatus("La pronunciación no está disponible en este navegador.", target);
      return false;
    }
    stopSpeech(target);
    setStatus("Escuchando las palabras…", target);
    var started = service.speak(words.join(". ") + ".", {
      rate: "normal",
      onEnd: function () {
        setStatus("Puedes escucharlas otra vez cuando quieras.", target);
      },
      onError: function () {
        setStatus("La pronunciación no está disponible ahora.", target);
      }
    });
    if (!started) {
      setStatus("La pronunciación no está disponible ahora.", target);
      return false;
    }
    return true;
  }

  function open(summary, target) {
    var data = summary && typeof summary === "object" ? summary : {};
    var words = Array.isArray(data.words) ? data.words : [];
    state.words = words.slice();
    state.meta = {
      level: data.level || "",
      title: data.title || "",
      hintsUsed: Math.max(0, Math.floor(Number(data.hintsUsed) || 0)),
      elapsedSeconds: Math.max(0, Math.floor(Number(data.elapsedSeconds) || 0))
    };
    hideFallback(target);
    var message = find(target, "[data-summary-message]");
    var score = find(target, "[data-summary-score]");
    if (message) {
      message.textContent = data.message || "¡Qué trabajo tan bonito!";
    }
    if (score) {
      score.textContent = (Number(data.totalPoints) || 0) + " puntos de logro";
    }
    renderWords(words, target);
    setStatus("", target);

    var views = viewsOf(target);
    var dialog = find(target, "[data-summary-dialog]");
    var document = doc(target);
    var viewMode = views && typeof views.show === "function";
    if (!dialog && !viewMode) {
      return false;
    }
    state.lastFocused = document && document.activeElement ? document.activeElement : null;
    if (viewMode) {
      views.show("resumen");
      var viewReplay = find(target, "[data-summary-replay]");
      if (viewReplay && typeof viewReplay.focus === "function") {
        viewReplay.focus();
      }
      return true;
    }
    if (typeof dialog.showModal === "function" && !isOpen(target)) {
      dialog.showModal();
    } else if (typeof dialog.setAttribute === "function") {
      dialog.setAttribute("open", "");
    }
    var replayButton = find(target, "[data-summary-replay]");
    if (replayButton && typeof replayButton.focus === "function") {
      replayButton.focus();
    }
    return true;
  }

  function wire(target) {
    var document = doc(target);
    if (!document || typeof document.querySelector !== "function") {
      return;
    }
    var replayButton = document.querySelector("[data-summary-replay]");
    var closeButton = document.querySelector("[data-summary-close]");
    var inviteButton = document.querySelector("[data-share-invite]");
    var storyButton = document.querySelector("[data-share-story]");
    var dialog = document.querySelector("[data-summary-dialog]");
    if (replayButton && typeof replayButton.addEventListener === "function") {
      replayButton.addEventListener("click", function () {
        replay(target);
      });
    }
    if (closeButton && typeof closeButton.addEventListener === "function") {
      closeButton.addEventListener("click", function () {
        close(target);
      });
    }
    if (inviteButton && typeof inviteButton.addEventListener === "function") {
      inviteButton.addEventListener("click", function () {
        shareInvite(target);
      });
    }
    if (storyButton && typeof storyButton.addEventListener === "function") {
      storyButton.addEventListener("click", function () {
        shareStory(target);
      });
    }
    if (dialog && typeof dialog.addEventListener === "function") {
      dialog.addEventListener("cancel", function () {
        stopSpeech(target);
        var previous = state.lastFocused;
        state.lastFocused = null;
        state.words = [];
        if (previous && typeof previous.focus === "function") {
          previous.focus();
        }
      });
    }
    if (typeof document.addEventListener === "function") {
      document.addEventListener("cruciword:viewchange", function (event) {
        var detail = event && event.detail ? event.detail : {};
        if (detail.view === "resumen") {
          return;
        }
        stopSpeech(target);
        state.words = [];
        state.lastFocused = null;
      });
    }
  }

  wire(root);

  return {
    open: function (summary) {
      return open(summary, root);
    },
    close: function () {
      return close(root);
    },
    replay: function () {
      return replay(root);
    },
    isOpen: function () {
      return isOpen(root);
    },
    getWords: function () {
      return state.words.slice();
    }
  };
});
