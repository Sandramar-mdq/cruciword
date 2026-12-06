(function () {
  "use strict";

  var button = document.querySelector("[data-clue-audio]");
  var clue = document.querySelector("[data-clue-text]");
  var status = document.querySelector("[data-audio-status]");
  var speech = window.CruciLocalSpeech;
  var attempt = 0;
  var warning = "";

  function openHelp() {
    if (typeof document.querySelectorAll !== "function") {
      return;
    }
    var panels = document.querySelectorAll("[data-audio-help]");
    for (var index = 0; index < panels.length; index += 1) {
      panels[index].open = true;
    }
  }

  function showWarning(message) {
    warning = message;
    if (status) {
      status.textContent = message;
      status.hidden = false;
      status.setAttribute("data-audio-warning", "true");
    }
    openHelp();
  }

  function clearWarning() {
    warning = "";
    if (!status) {
      return;
    }
    status.textContent = "";
    status.hidden = true;
    if (typeof status.removeAttribute === "function") {
      status.removeAttribute("data-audio-warning");
    }
  }

  function disabledService() {
    showWarning(
      "Este navegador no puede leer en voz alta. Revisá la guía de audio en la Portada."
    );
    if (button) {
      button.disabled = true;
      button.textContent = "VOZ NO DISPONIBLE";
      button.setAttribute(
        "aria-label",
        "La lectura en voz alta no está disponible en este navegador"
      );
    }
    window.CruciAudio = {
      isEnabled: function () {
        return false;
      },
      stop: function () {},
      getWarning: function () {
        return warning;
      }
    };
  }

  if (!button || !clue || !speech || !speech.isSupported()) {
    disabledService();
    return;
  }

  function enabled() {
    return !!(window.CruciStorage && window.CruciStorage.getAudio());
  }

  function sync() {
    var active = enabled();
    button.setAttribute("aria-pressed", String(active));
    button.textContent = active ? "DETENER LECTURA" : "ESCUCHAR PISTA";
  }

  function stop() {
    attempt += 1;
    speech.stop();
    if (window.CruciStorage) {
      window.CruciStorage.setAudio(false);
    }
    sync();
  }

  function spokenText() {
    var prepared = clue.getAttribute("data-clue-audio-text");
    if (prepared && prepared.trim()) {
      return prepared.trim();
    }
    var definition = clue.getAttribute("data-clue-definition") || "";
    var example = clue.getAttribute("data-clue-example") || "";
    return [definition.trim(), example.trim()].filter(Boolean).join(". ");
  }

  function isCancellation(event) {
    var reason =
      event && typeof event.error === "string" ? event.error.toLowerCase() : "";
    return (
      reason === "canceled" ||
      reason === "cancelled" ||
      reason === "interrupted"
    );
  }

  function warnStartFailure() {
    showWarning(
      "No se pudo iniciar la voz. Revisá la guía de audio en la Portada."
    );
  }

  button.addEventListener("click", function () {
    if (enabled()) {
      stop();
      return;
    }

    clearWarning();
    attempt += 1;
    var current = attempt;
    var started = speech.speak(spokenText(), {
      rate: "normal",
      onEnd: function () {
        if (current === attempt) {
          stop();
        }
      },
      onError: function (event) {
        if (current !== attempt || isCancellation(event)) {
          return;
        }
        warnStartFailure();
        stop();
      }
    });
    if (!started) {
      warnStartFailure();
      stop();
      return;
    }
    if (current !== attempt) {
      return;
    }

    if (typeof document !== "undefined" && typeof document.dispatchEvent === "function" && typeof CustomEvent === "function") {
      document.dispatchEvent(
        new CustomEvent("cruciword:hintused", {
          detail: { clueKey: clue.getAttribute("data-clue-key") || "" }
        })
      );
    }

    if (window.CruciStorage) {
      window.CruciStorage.setAudio(true);
    }
    sync();
  });

  sync();
  window.CruciAudio = {
    isEnabled: enabled,
    stop: stop,
    getWarning: function () {
      return warning;
    }
  };
}());
