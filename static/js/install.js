(function () {
  "use strict";

  var deferred = null;
  var installed = false;

  function isStandalone() {
    if (window.matchMedia && window.matchMedia("(display-mode: standalone)").matches) {
      return true;
    }
    return window.navigator.standalone === true;
  }

  function button() {
    return document.querySelector("[data-install-app]");
  }

  function statusNode() {
    return document.querySelector("[data-install-status]");
  }

  function setStatus(message) {
    var node = statusNode();
    if (!node) {
      return;
    }
    var text = message ? String(message) : "";
    node.textContent = text;
    node.hidden = !text;
  }

  function hide() {
    var node = button();
    if (node) {
      node.hidden = true;
      node.disabled = false;
    }
  }

  function show() {
    var node = button();
    if (!node || installed || isStandalone()) {
      return;
    }
    node.hidden = false;
    node.disabled = false;
  }

  function onInstalled() {
    installed = true;
    deferred = null;
    hide();
    setStatus("App instalada.");
  }

  function showManualInstructions() {
    setStatus("Para instalar: en el menú de tu navegador elige “Instalar app” o “Agregar a pantalla de inicio”.");
  }

  function wire() {
    var node = button();
    if (!node || node.getAttribute("data-install-ready") === "true") {
      return;
    }
    node.setAttribute("data-install-ready", "true");
    if (isStandalone()) {
      installed = true;
      hide();
      setStatus("App instalada.");
      return;
    }
    show();
    node.addEventListener("click", function () {
      if (deferred) {
        var promptEvent = deferred;
        deferred = null;
        node.disabled = true;
        try {
          var result = promptEvent.prompt();
          Promise.resolve(result).then(function (choice) {
            node.disabled = false;
            var outcome = choice && choice.outcome ? choice.outcome : null;
            if (outcome === "accepted") {
              onInstalled();
              return;
            }
            setStatus("");
            show();
          }).catch(function () {
            node.disabled = false;
            show();
          });
        } catch (error) {
          node.disabled = false;
          showManualInstructions();
        }
        return;
      }
      showManualInstructions();
    });

    window.addEventListener("beforeinstallprompt", function (event) {
      if (installed || isStandalone()) {
        return;
      }
      event.preventDefault();
      deferred = event;
      setStatus("");
      show();
    });

    window.addEventListener("appinstalled", function () {
      onInstalled();
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", wire);
  } else {
    wire();
  }

  window.CruciInstall = { isStandalone: isStandalone };
})();
