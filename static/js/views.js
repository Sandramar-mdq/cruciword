(function () {
  "use strict";

  var root = document.querySelector("[data-view-root]");
  if (!root) {
    return;
  }

  var panels = Array.prototype.slice.call(
    root.querySelectorAll("[data-view-panel]")
  );
  if (!panels.length) {
    return;
  }

  var valid = {};
  panels.forEach(function (panel) {
    valid[panel.getAttribute("data-view-panel")] = panel;
  });

  var current = root.getAttribute("data-view");
  if (!valid[current]) {
    current = panels[0].getAttribute("data-view-panel");
  }

  function panelFor(name) {
    return valid[name] || null;
  }

  function focusTarget(panel) {
    if (!panel) {
      return null;
    }
    var active = panel.querySelector('[data-cell-index][aria-current="true"]');
    if (active) {
      return active;
    }
    return (
      panel.querySelector("[data-view-focus]") ||
      panel.querySelector("h1, h2, h3") ||
      panel
    );
  }

  function focusPanel(panel) {
    var target = focusTarget(panel);
    if (!target || typeof target.focus !== "function") {
      return;
    }
    try {
      target.focus({ preventScroll: true });
    } catch (error) {
      target.focus();
    }
  }

  function notify(previous) {
    if (typeof document.dispatchEvent !== "function") {
      return;
    }
    var event;
    try {
      event = new CustomEvent("cruciword:viewchange", {
        detail: { view: current, previous: previous }
      });
    } catch (error) {
      return;
    }
    document.dispatchEvent(event);
  }

  function show(name, options) {
    var panel = panelFor(name);
    if (!panel) {
      return current;
    }
    var config = options || {};
    var previous = current;
    current = name;
    root.setAttribute("data-view", current);
    panels.forEach(function (item) {
      item.hidden = item !== panel;
    });
    if (config.focus !== false) {
      focusPanel(panel);
    }
    if (config.scroll !== false && typeof window.scrollTo === "function") {
      try {
        window.scrollTo(0, 0);
      } catch (error) {
        window.scrollTo(0, 0);
      }
    }
    if (!config.silent) {
      notify(previous);
    }
    return current;
  }

  function wire() {
    document.addEventListener("click", function (event) {
      var target = event.target;
      if (!target || typeof target.closest !== "function") {
        return;
      }
      var trigger = target.closest("[data-view-go]");
      if (!trigger || !root.contains(trigger)) {
        return;
      }
      event.preventDefault();
      show(trigger.getAttribute("data-view-go"));
    });
  }

  panels.forEach(function (panel) {
    panel.hidden = panel.getAttribute("data-view-panel") !== current;
  });
  root.setAttribute("data-view", current);
  wire();

  window.CruciViews = {
    show: show,
    current: function () {
      return current;
    },
    root: root
  };
}());
