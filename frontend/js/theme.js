"use strict";

/* Theme switcher + ambient chrome (scanlines, footer).
   Loaded on every page; purely presentational — no app logic. */
(function () {
  const KEY = "vb-theme";
  const THEMES = ["neon", "dystopian"];

  function current() {
    const t = document.documentElement.dataset.theme;
    return THEMES.includes(t) ? t : "neon";
  }

  function apply(theme) {
    document.documentElement.dataset.theme = theme;
    try { localStorage.setItem(KEY, theme); } catch (_) { /* private mode */ }
    const btn = document.getElementById("theme-switch");
    if (btn) btn.textContent = theme === "neon" ? "theme: neon grid" : "theme: dystopian";
  }

  function toggle() {
    apply(current() === "neon" ? "dystopian" : "neon");
  }

  function injectChrome() {
    if (!document.getElementById("scroll-progress")) {
      const progress = document.createElement("div");
      progress.id = "scroll-progress";
      progress.className = "scroll-progress";
      progress.setAttribute("aria-hidden", "true");
      document.body.prepend(progress);
    }

    if (!document.getElementById("scanlines")) {
      const scan = document.createElement("div");
      scan.id = "scanlines";
      scan.className = "scanlines";
      scan.setAttribute("aria-hidden", "true");
      document.body.appendChild(scan);
    }

    if (!document.querySelector(".site-footer")) {
      const footer = document.createElement("footer");
      footer.className = "site-footer";
      footer.innerHTML =
        '<div class="container">' +
        '<span class="foot-brand">VENUE BOOKER</span>' +
        '<span class="foot-sep">//</span>' +
        '<span>NIGHT GRID TERMINAL</span>' +
        '<span class="foot-sep">//</span>' +
        '<span>ALL SYSTEMS NOMINAL</span>' +
        "</div>";
      document.body.appendChild(footer);
    }

    if (!document.getElementById("theme-switch")) {
      const btn = document.createElement("button");
      btn.id = "theme-switch";
      btn.className = "theme-switch";
      btn.type = "button";
      btn.setAttribute("aria-label", "Toggle color theme");
      btn.title = "Switch between neon grid and dystopian themes";
      btn.addEventListener("click", toggle);
      document.body.appendChild(btn);
      btn.textContent = current() === "neon" ? "theme: neon grid" : "theme: dystopian";
    }
  }

  if (document.readyState === "loading") {
    document.addEventListener("DOMContentLoaded", injectChrome);
  } else {
    injectChrome();
  }
})();
