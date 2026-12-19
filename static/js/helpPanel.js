(function () {
  "use strict";

  var toggle = document.querySelector("[data-help-toggle]");
  var panel = document.querySelector("[data-help-panel]");

  if (!toggle || !panel) {
    return;
  }

  var closeButton = panel.querySelector("[data-help-close]");

  function setOpen(open) {
    panel.hidden = !open;
    toggle.setAttribute("aria-expanded", String(open));
  }

  toggle.addEventListener("click", function () {
    setOpen(panel.hidden);
  });

  if (closeButton) {
    closeButton.addEventListener("click", function () {
      setOpen(false);
    });
  }

  document.addEventListener("keydown", function (event) {
    if (event.key === "Escape" && !panel.hidden) {
      setOpen(false);
    }
  });
}());
