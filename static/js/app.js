(function () {
  "use strict";

  var status = document.getElementById("cw-connection-status");

  function update(online) {
    if (!status) {
      return;
    }
    status.textContent = online
      ? "Listo para jugar"
      : "Sin conexión: tu progreso se guarda aquí";
    status.setAttribute("data-online", String(online));
  }

  function flush() {
    if (window.CruciFeedback && typeof window.CruciFeedback.flushPending === "function") {
      window.CruciFeedback.flushPending().catch(function () {
        return null;
      });
    }
    if (window.CruciTelemetry && typeof window.CruciTelemetry.flushPending === "function") {
      window.CruciTelemetry.flushPending().catch(function () {
        return null;
      });
    }
    if (!window.CruciApi) {
      return;
    }
    if (typeof window.CruciApi.flushPending === "function") {
      window.CruciApi.flushPending().catch(function () {
        return null;
      });
      return;
    }
    if (typeof window.CruciApi.flushQueue === "function") {
      window.CruciApi.flushQueue();
    }
  }

  update(navigator.onLine);
  if (window.CruciTelemetry && typeof window.CruciTelemetry.trackAppOpen === "function") {
    window.CruciTelemetry.trackAppOpen().catch(function () {
      return null;
    });
  }
  flush();

  window.addEventListener("online", function () {
    update(true);
    flush();
    if (window.CruciClassrooms) {
      window.CruciClassrooms.refresh();
    }
  });

  window.addEventListener("offline", function () {
    update(false);
  });

  if ("serviceWorker" in navigator) {
    window.addEventListener("load", function () {
      navigator.serviceWorker
        .register("/sw.js", { scope: "/" })
        .catch(function () {
          update(navigator.onLine);
        });
    });
  }
}());
