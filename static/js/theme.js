(function () {
  "use strict";

  var THEME_COLORS = Object.freeze({
    crema: "#F7EFD9",
    domingo: "#F0EBE1",
    pizarra: "#1C1E1B"
  });

  function current() {
    return document.documentElement.getAttribute("data-theme") || "crema";
  }

  function syncControls(theme) {
    var buttons = document.querySelectorAll("[data-theme-choice]");
    Array.prototype.forEach.call(buttons, function (button) {
      button.setAttribute(
        "aria-pressed",
        String(button.getAttribute("data-theme-choice") === theme)
      );
    });

    var meta = document.querySelector('meta[name="theme-color"]');
    if (meta) {
      meta.setAttribute("content", THEME_COLORS[theme] || THEME_COLORS.crema);
    }
  }

  function setTheme(theme) {
    if (!Object.prototype.hasOwnProperty.call(THEME_COLORS, theme)) {
      return;
    }
    document.documentElement.setAttribute("data-theme", theme);
    syncControls(theme);
    if (window.CruciStorage) {
      window.CruciStorage.setTheme(theme);
    }
  }

  function prefersReducedMotion() {
    return !!(
      window.matchMedia &&
      window.matchMedia("(prefers-reduced-motion: reduce)").matches
    );
  }

  function highlightThemeSelector(selector) {
    selector.classList.remove("cw-theme-switcher--highlight");
    void selector.offsetWidth;
    selector.classList.add("cw-theme-switcher--highlight");
  }

  function activateThemeSelector(event) {
    var selector = document.getElementById("temas");
    if (!selector) {
      return false;
    }

    event.preventDefault();

    if (typeof selector.scrollIntoView === "function") {
      selector.scrollIntoView({
        behavior: prefersReducedMotion() ? "auto" : "smooth",
        block: "center"
      });
    } else if (typeof window.scrollTo === "function") {
      var top =
        selector.getBoundingClientRect().top + (window.pageYOffset || 0) - 24;
      window.scrollTo(0, top);
    }

    highlightThemeSelector(selector);

    var firstButton = selector.querySelector("[data-theme-choice]");
    if (firstButton && typeof firstButton.focus === "function") {
      firstButton.focus({ preventScroll: true });
    }

    if (window.history && typeof window.history.replaceState === "function") {
      window.history.replaceState(null, "", "#temas");
    }

    return true;
  }

  document.addEventListener("DOMContentLoaded", function () {
    syncControls(current());
  });

  document.addEventListener("animationend", function (event) {
    var target = event.target;
    if (!target || !target.classList) {
      return;
    }
    if (target.classList.contains("cw-theme-switcher--highlight")) {
      target.classList.remove("cw-theme-switcher--highlight");
    }
  });

  document.addEventListener("click", function (event) {
    var target = event.target;
    if (!target || typeof target.closest !== "function") {
      return;
    }

    var themeLink = target.closest('a[href="#temas"]');
    if (themeLink) {
      activateThemeSelector(event);
      return;
    }

    var button = target.closest("[data-theme-choice]");
    if (button) {
      setTheme(button.getAttribute("data-theme-choice"));
    }
  });

  window.CruciThemes = { current: current, set: setTheme };
}());
