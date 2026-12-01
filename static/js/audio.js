(function () {
  "use strict";

  var button = document.querySelector("[data-clue-audio]");
  var clue = document.querySelector("[data-clue-text]");
  var speech = window.CruciLocalSpeech;

  function disabledService() {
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
      stop: function () {}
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

  button.addEventListener("click", function () {
    if (enabled()) {
      stop();
      return;
    }

    var started = speech.speak(spokenText(), {
      rate: "normal",
      onEnd: stop,
      onError: stop
    });
    if (!started) {
      stop();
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
  window.CruciAudio = { isEnabled: enabled, stop: stop };
}());
