(function () {
  "use strict";

  var MESSAGES = Object.freeze({
    yes: "Gracias. Tu sugerencia nos ayuda a sumar más vocabulario.",
    no: "Gracias. Seguiremos sumando contenido poco a poco.",
    queued: "Gracias. Se enviará cuando vuelva la conexión."
  });

  function store() {
    return window.CruciStorage || null;
  }

  function api() {
    return window.CruciApi || null;
  }

  function normalizeChoice(value) {
    if (value === "yes" || value === true) {
      return "yes";
    }
    if (value === "no" || value === false) {
      return "no";
    }
    return null;
  }

  function cleanText(value) {
    if (value === null || value === undefined) {
      return "";
    }
    return String(value).replace(/\s+/g, " ").trim().slice(0, 280);
  }

  function newId() {
    if (window.crypto && typeof window.crypto.randomUUID === "function") {
      return window.crypto.randomUUID();
    }
    return "fb-" + Date.now().toString(36) + "-" + Math.random().toString(36).slice(2, 10);
  }

  function readState() {
    var storage = store();
    if (storage && typeof storage.getFeedbackSurvey === "function") {
      var value = storage.getFeedbackSurvey();
      if (value && typeof value === "object") {
        return value;
      }
    }
    return { choice: null, suggestion: "", updatedAt: null };
  }

  function writeState(next) {
    var storage = store();
    var value = {
      choice: normalizeChoice(next && next.choice),
      suggestion: cleanText(next && next.suggestion),
      updatedAt: new Date().toISOString()
    };
    if (storage && typeof storage.setFeedbackSurvey === "function") {
      storage.setFeedbackSurvey(value);
    }
    return value;
  }

  function activeContext() {
    var board = window.CruciBoard;
    if (board && typeof board.getActivePackContext === "function") {
      var ctx = board.getActivePackContext();
      if (ctx && typeof ctx === "object") {
        return ctx;
      }
    }
    var storage = store();
    if (storage && typeof storage.getPractice === "function") {
      var practice = storage.getPractice();
      if (practice && practice.source === "packs") {
        return {
          level: practice.level || null,
          packId: practice.pack_id || null
        };
      }
      if (practice && practice.level) {
        return { level: practice.level, packId: null };
      }
    }
    return { level: null, packId: null };
  }

  function payloadFor(choice, suggestion) {
    var context = activeContext();
    return {
      client_event_id: newId(),
      needs_more_content: choice === "yes",
      suggestion_text: choice === "yes" ? cleanText(suggestion) || null : null,
      cefr_level: context.level || null,
      pack_id: context.packId || null
    };
  }

  function queuePayload(payload) {
    var storage = store();
    if (!storage || typeof storage.enqueueFeedback !== "function") {
      return false;
    }
    storage.enqueueFeedback(payload);
    return true;
  }

  function sendPayload(payload) {
    var client = api();
    if (!navigator.onLine || !client || typeof client.request !== "function") {
      queuePayload(payload);
      return Promise.resolve({ queued: true });
    }
    return client.request("/api/feedback", {
      method: "POST",
      body: payload,
      auth: false
    }).then(function () {
      return { ok: true };
    }).catch(function () {
      queuePayload(payload);
      return { queued: true };
    });
  }

  function flushPending() {
    var storage = store();
    var client = api();
    if (!storage || typeof storage.getFeedbackQueue !== "function" || !navigator.onLine) {
      return Promise.resolve(0);
    }
    if (!client || typeof client.request !== "function") {
      return Promise.resolve(0);
    }
    var queue = storage.getFeedbackQueue();
    if (!queue.length) {
      return Promise.resolve(0);
    }
    var sent = 0;
    function next(index) {
      if (index >= queue.length) {
        return Promise.resolve(sent);
      }
      var item = queue[index];
      var body = item && item.body ? item.body : item;
      if (!body || !body.client_event_id) {
        if (typeof storage.removeFeedbackQueued === "function") {
          storage.removeFeedbackQueued(item && item.id);
        }
        return next(index + 1);
      }
      return client.request("/api/feedback", { method: "POST", body: body, auth: false })
        .then(function () {
          if (typeof storage.removeFeedbackQueued === "function") {
            storage.removeFeedbackQueued(item.id);
          }
          sent += 1;
          return next(index + 1);
        })
        .catch(function () {
          return Promise.resolve(sent);
        });
    }
    return next(0);
  }

  function statusNode(control) {
    return control ? control.querySelector("[data-feedback-status]") : null;
  }

  function setStatus(control, message) {
    var node = statusNode(control);
    if (node) {
      node.textContent = message || "";
    }
  }

  function sync(control) {
    var state = readState();
    if (!control) {
      return;
    }
    var options = control.querySelectorAll("[data-feedback-option]");
    Array.prototype.forEach.call(options, function (button) {
      var active = normalizeChoice(button.getAttribute("data-feedback-option")) === state.choice;
      button.setAttribute("aria-pressed", active ? "true" : "false");
      button.classList.toggle("cw-feedback-option--active", active);
    });
    var followup = control.querySelector("[data-feedback-followup]");
    if (followup) {
      followup.hidden = state.choice !== "yes";
    }
    var textarea = control.querySelector("[data-feedback-suggestion]");
    if (textarea && textarea.value !== (state.suggestion || "")) {
      textarea.value = state.suggestion || "";
    }
  }

  function rememberChoice(choice) {
    var current = readState();
    return writeState({ choice: choice, suggestion: choice === "yes" ? current.suggestion : "" });
  }

  function submit(control, choice, suggestion) {
    var payload = payloadFor(choice, suggestion);
    rememberChoice(choice);
    if (choice === "yes") {
      writeState({ choice: "yes", suggestion: cleanText(suggestion) });
    }
    return sendPayload(payload).then(function (result) {
      if (choice === "yes") {
        writeState({ choice: null, suggestion: "" });
      }
      sync(control);
      if (result && result.queued) {
        setStatus(control, MESSAGES.queued);
      } else {
        setStatus(control, MESSAGES[choice]);
      }
      return result;
    });
  }

  function wire(control) {
    if (!control || control.getAttribute("data-feedback-ready") === "true") {
      return;
    }
    control.setAttribute("data-feedback-ready", "true");
    sync(control);

    control.addEventListener("click", function (event) {
      var target = event.target;
      if (!target || typeof target.closest !== "function") {
        return;
      }
      var send = target.closest("[data-feedback-send]");
      if (send && control.contains(send)) {
        var textarea = control.querySelector("[data-feedback-suggestion]");
        var suggestion = textarea ? textarea.value : "";
        writeState({ choice: "yes", suggestion: suggestion });
        submit(control, "yes", suggestion);
        return;
      }
      var button = target.closest("[data-feedback-option]");
      if (!button || !control.contains(button)) {
        return;
      }
      var choice = normalizeChoice(button.getAttribute("data-feedback-option"));
      if (!choice) {
        return;
      }
      if (choice === "yes") {
        writeState({ choice: "yes", suggestion: "" });
        sync(control);
        setStatus(control, "Escribe tu sugerencia y pulsa Enviar.");
        var input = control.querySelector("[data-feedback-suggestion]");
        if (input) {
          input.value = "";
          if (typeof input.focus === "function") {
            input.focus();
          }
        }
        return;
      }
      writeState({ choice: "no", suggestion: "" });
      submit(control, "no", "");
    });

    control.addEventListener("input", function (event) {
      var target = event.target;
      if (!target || !target.matches || !target.matches("[data-feedback-suggestion]")) {
        return;
      }
      var current = readState();
      writeState({ choice: "yes", suggestion: target.value });
      if (!current || current.choice !== "yes") {
        sync(control);
      }
    });
  }

  function init() {
    var controls = document.querySelectorAll("[data-feedback-control]");
    Array.prototype.forEach.call(controls, function (control) {
      wire(control);
    });
    flushPending().then(function (sent) {
      if (!sent) {
        return;
      }
      Array.prototype.forEach.call(controls, function (control) {
        var state = readState();
        if (state.choice) {
          setStatus(control, MESSAGES[state.choice]);
        }
      });
    });
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", init);
  } else {
    init();
  }

  window.addEventListener("online", function () {
    flushPending();
  });

  window.CruciFeedback = {
    getChoice: function () { return readState().choice; },
    setChoice: function (value) { return writeState({ choice: value, suggestion: "" }).choice; },
    flushPending: flushPending
  };
})();
