(function () {
  "use strict";

  var ALLOWED = Object.freeze({
    util: true,
    masomenos: true,
    nomejor: true
  });

  var MESSAGES = Object.freeze({
    util: "Gracias por contarnos. ¡Qué bueno que te sirvió!",
    masomenos: "Gracias por contarnos. Seguiremos mejorando.",
    nomejor: "Gracias por contarnos. Lo tendremos en cuenta."
  });

  function storage() {
    return window.CruciStorage || null;
  }

  function normalize(value) {
    return typeof value === "string" && ALLOWED[value] ? value : null;
  }

  function getChoice() {
    var store = storage();
    if (!store || typeof store.getFeedback !== "function") {
      return null;
    }
    return normalize(store.getFeedback());
  }

  function setChoice(value) {
    var next = normalize(value);
    var store = storage();
    if (!store || typeof store.setFeedback !== "function") {
      return null;
    }
    store.setFeedback(next);
    return next;
  }

  function sync(control, choice) {
    if (!control || typeof control.querySelectorAll !== "function") {
      return;
    }
    var options = control.querySelectorAll("[data-feedback-option]");
    Array.prototype.forEach.call(options, function (button) {
      var active = normalize(button.getAttribute("data-feedback-option")) === choice;
      button.setAttribute("aria-pressed", active ? "true" : "false");
      button.classList.toggle("cw-feedback-option--active", active);
    });
    var status = control.querySelector("[data-feedback-status]");
    if (status) {
      status.textContent = choice ? MESSAGES[choice] : "";
    }
  }

  function wire(control) {
    if (!control || control.getAttribute("data-feedback-ready") === "true") {
      return;
    }
    control.setAttribute("data-feedback-ready", "true");
    sync(control, getChoice());
    control.addEventListener("click", function (event) {
      var target = event.target;
      if (!target || typeof target.closest !== "function") {
        return;
      }
      var button = target.closest("[data-feedback-option]");
      if (!button || !control.contains(button)) {
        return;
      }
      var choice = normalize(button.getAttribute("data-feedback-option"));
      if (!choice) {
        return;
      }
      setChoice(choice);
      sync(control, choice);
    });
  }

  function init() {
    var controls = document.querySelectorAll("[data-feedback-control]");
    Array.prototype.forEach.call(controls, function (control) {
      wire(control);
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }

  window.CruciFeedback = {
    getChoice: getChoice,
    setChoice: setChoice
  };
})();
