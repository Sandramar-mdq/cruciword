(function () {
  "use strict";

  var button = document.querySelector("[data-sound-toggle]");
  if (!button) {
    return;
  }

  var label = button.querySelector("[data-sound-toggle-label]");
  var mutedIcon = button.querySelector(".cw-sound-icon--muted");
  var soundIcon = button.querySelector(".cw-sound-icon--on");
  var ambient = window.CruciAmbientAudio;

  function setUnavailable() {
    button.disabled = true;
    button.setAttribute("aria-pressed", "false");
    button.setAttribute("data-sound-state", "unavailable");
    button.setAttribute("aria-label", "Los efectos de sonido no están disponibles");
    if (label) {
      label.textContent = "SONIDO NO DISPONIBLE";
    }
    if (mutedIcon) {
      mutedIcon.hidden = true;
    }
    if (soundIcon) {
      soundIcon.hidden = true;
    }
  }

  if (!ambient || typeof ambient.isMuted !== "function" || !ambient.isSupported()) {
    setUnavailable();
    return;
  }

  function sync() {
    var muted = ambient.isMuted() === true;
    button.setAttribute("aria-pressed", String(muted));
    button.setAttribute("data-sound-state", muted ? "muted" : "on");
    button.setAttribute(
      "aria-label",
      muted ? "Activar efectos de sonido" : "Silenciar efectos de sonido"
    );
    if (label) {
      label.textContent = muted ? "SONIDO SILENCIADO" : "SONIDO ACTIVO";
    }
    if (mutedIcon) {
      mutedIcon.hidden = !muted;
    }
    if (soundIcon) {
      soundIcon.hidden = muted;
    }
  }

  button.addEventListener("click", function () {
    ambient.setMuted(!ambient.isMuted());
    if (!ambient.isMuted()) {
      ambient.unlock();
    }
    sync();
  });

  ambient.sync();
  sync();
  window.CruciAmbientControls = { sync: sync };
}());
