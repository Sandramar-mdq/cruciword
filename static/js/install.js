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
    if (!node || installed || isStandalone() || !deferred) {
      return;
    }
    node.hidden = false;
  }

  function onInstalled() {
    installed = true;
    deferred = null;
    hide();
    setStatus("CruciWord ya está instalada.");
  }

  function wire() {
    var node = button();
    if (!node || node.getAttribute("data-install-ready") === "true") {
      return;
    }
    node.setAttribute("data-install-ready", "true");
    node.hidden = true;
    if (isStandalone()) {
      installed = true;
      return;
    }
    node.addEventListener("click", function () {
      if (!deferred) {
        hide();
        return;
      }
      var promptEvent = deferred;
      deferred = null;
      node.disabled = true;
      try {
        var result = promptEvent.prompt();
        Promise.resolve(result).then(function (choice) {
          node.disabled = false;
          var outcome = choice && choice.outcome ? choice.outcome : null;
          if (outcome === "accepted") {
            hide();
            setStatus("Instalación iniciada.");
            return;
          }
          hide();
        }).catch(function () {
          node.disabled = false;
          hide();
        });
      } catch (error) {
        node.disabled = false;
        hide();
      }
    });

    window.addEventListener("beforeinstallprompt", function (event) {
      if (installed || isStandalone()) {
        return;
      }
      event.preventDefault();
      deferred = event;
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
