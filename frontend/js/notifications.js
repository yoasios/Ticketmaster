"use strict";

/* ---------- Real-time notifications (WebSocket + Redis pub/sub backend) ---------- */

const Notifications = (() => {
  const state = {
    ws: null,
    notifications: [],
    unread: 0,
    retryTimer: null,
    pingTimer: null,
    stopped: false,
    panelOpen: false
  };

  const MAX_NOTIFICATIONS = 50;
  const COOKIE_NAME = "tm_notifs";
  const MAX_STORED = 15;          // cookie size is capped ~4KB
  const MAX_BODY_LEN = 140;
  const COOKIE_MAX_AGE = 60 * 60 * 24 * 30; // 30 days

  /* ---------- Cookie persistence (no backend storage needed) ---------- */

  function getCookie(name) {
    const prefix = name + "=";
    for (const part of document.cookie.split(";")) {
      const c = part.trim();
      if (c.startsWith(prefix)) return decodeURIComponent(c.slice(prefix.length));
    }
    return null;
  }

  function saveCookie() {
    // Keep only fields we render; newest first; fit under cookie size limit.
    const slim = state.notifications.slice(0, MAX_STORED).map(n => ({
      type: n.type || "info",
      title: n.title || "Notification",
      body: typeof n.body === "string" ? n.body.slice(0, MAX_BODY_LEN) : "",
      link: typeof n.link === "string" ? n.link : null,
      created_at: n.created_at || null,
      read: !!n.read
    }));
    let value = encodeURIComponent(JSON.stringify(slim));
    // Shrink until it fits (~3.5KB safe under the 4KB browser limit)
    while (slim.length > 1 && value.length > 3500) {
      slim.pop();
      value = encodeURIComponent(JSON.stringify(slim));
    }
    const secure = location.protocol === "https:" ? "; Secure" : "";
    document.cookie = `${COOKIE_NAME}=${value}; path=/; max-age=${COOKIE_MAX_AGE}; SameSite=Lax${secure}`;
  }

  function loadCookie() {
    const raw = getCookie(COOKIE_NAME);
    if (!raw) return [];
    try {
      const arr = JSON.parse(raw);
      return Array.isArray(arr) ? arr.filter(n => n && typeof n === "object") : [];
    } catch (_) {
      return [];
    }
  }

  function markAllRead() {
    let changed = false;
    for (const n of state.notifications) {
      if (!n.read) { n.read = true; changed = true; }
    }
    if (changed) saveCookie();
  }

  function wsUrl() {
    const proto = location.protocol === "https:" ? "wss" : "ws";
    return `${proto}://${location.host}/ws/notifications`;
  }

  function ensureDom() {
    const headerInner = $(".header-inner");
    if (!headerInner || $("#notif-root")) return;

    const root = h("div", { id: "notif-root", class: "notif-root" });
    const bell = h("button", {
      id: "notif-bell", class: "notif-bell", type: "button",
      "aria-label": "Notifications", "aria-expanded": "false",
      onclick: togglePanel
    },
      h("span", { class: "notif-bell-icon", "aria-hidden": "true" }, "◈"),
      h("span", { id: "notif-badge", class: "notif-badge", hidden: true }, "0"));

    const panel = h("div", { id: "notif-panel", class: "notif-panel", hidden: true },
      h("div", { class: "notif-panel-head" },
        h("strong", {}, "Notifications"),
        h("button", { class: "btn btn-ghost btn-sm", type: "button", onclick: clearAll }, "Clear")),
      h("div", { id: "notif-list", class: "notif-list" },
        h("p", { class: "muted notif-empty" }, "No notifications yet")));

    const toasts = h("div", { id: "notif-toasts", class: "notif-toasts", "aria-live": "polite" });

    root.append(bell, panel);
    headerInner.append(root);
    document.body.append(toasts);

    document.addEventListener("click", ev => {
      if (state.panelOpen && !ev.target.closest("#notif-root")) {
        setPanelOpen(false);
      }
    });
  }

  function setPanelOpen(open) {
    state.panelOpen = open;
    const panel = $("#notif-panel");
    const bell = $("#notif-bell");
    if (panel) panel.hidden = !open;
    if (bell) bell.setAttribute("aria-expanded", String(open));
    if (open) {
      markAllRead();
      state.unread = 0;
      updateBadge();
      renderPanel();
    }
  }

  function togglePanel() {
    setPanelOpen(!state.panelOpen);
    if (state.panelOpen) {
      state.unread = 0;
      updateBadge();
    }
  }

  function markRead(n) {
    if (n && !n.read) {
      n.read = true;
      if (state.unread > 0) state.unread -= 1;
      updateBadge();
      saveCookie();
    }
  }

  function updateBadge() {
    const badge = $("#notif-badge");
    if (!badge) return;
    badge.hidden = state.unread === 0;
    badge.textContent = state.unread > 99 ? "99+" : String(state.unread);
  }

  function renderPanel() {
    const list = $("#notif-list");
    if (!list) return;
    list.replaceChildren();
    if (!state.notifications.length) {
      list.append(h("p", { class: "muted notif-empty" }, "No notifications yet"));
      return;
    }
    for (const n of state.notifications) {
      list.append(h("button", {
        class: "notif-item", type: "button",
        onclick: () => { openNotification(n); setPanelOpen(false); }
      },
        h("span", { class: "notif-item-title" }, n.title || "Notification"),
        n.body ? h("span", { class: "notif-item-body muted" }, n.body) : null,
        n.created_at ? h("span", { class: "notif-item-time muted" }, formatDateTime(n.created_at)) : null));
    }
  }

  function openNotification(n) {
    markRead(n);
    if (n.link) location.href = n.link;
  }

  function clearStored() {
    state.notifications = [];
    state.unread = 0;
    const secure = location.protocol === "https:" ? "; Secure" : "";
    document.cookie = `${COOKIE_NAME}=; path=/; max-age=0; SameSite=Lax${secure}`;
  }

  function clearAll() {
    clearStored();
    updateBadge();
    renderPanel();
  }

  function addNotification(n) {
    if (!n || typeof n !== "object") return;
    n.read = false;
    state.notifications.unshift(n);
    if (state.notifications.length > MAX_NOTIFICATIONS) {
      state.notifications.length = MAX_NOTIFICATIONS;
    }
    state.unread += 1;
    updateBadge();
    saveCookie();
    if (state.panelOpen) renderPanel();
    showToast(n);
  }

  function showToast(n) {
    const toasts = $("#notif-toasts");
    if (!toasts) return;
    const toast = h("div", { class: "notif-toast", role: "status" },
      h("div", { class: "notif-toast-head" },
        h("strong", {}, n.title || "Notification"),
        h("button", { class: "notif-toast-close", type: "button", "aria-label": "Dismiss",
          onclick: () => toast.remove() }, "×")),
      n.body ? h("p", { class: "notif-toast-body" }, n.body) : null);
    if (n.link) {
      toast.classList.add("clickable");
      toast.addEventListener("click", ev => {
        if (ev.target.closest(".notif-toast-close")) return;
        location.href = n.link;
      });
    }
    toasts.append(toast);
    setTimeout(() => toast.classList.add("show"), 10);
    setTimeout(() => {
      toast.classList.remove("show");
      setTimeout(() => toast.remove(), 400);
    }, 8000);
  }

  function connect() {
    if (state.stopped || state.ws) return;
    let ws;
    try {
      ws = new WebSocket(wsUrl());
    } catch (_) {
      scheduleRetry();
      return;
    }
    state.ws = ws;

    ws.onopen = () => {
      state.pingTimer = setInterval(() => {
        try { ws.send("ping"); } catch (_) {}
      }, 25000);
    };

    ws.onmessage = ev => {
      try {
        const data = JSON.parse(ev.data);
        if (data && data.type !== "pong") addNotification(data);
      } catch (_) {}
    };

    ws.onclose = ev => {
      state.ws = null;
      clearInterval(state.pingTimer);
      state.pingTimer = null;
      // 4401 = unauthenticated; don't retry (user is logged out or on a public page)
      if (ev.code === 4401) {
        state.stopped = true;
        return;
      }
      scheduleRetry();
    };

    ws.onerror = () => {
      try { ws.close(); } catch (_) {}
    };
  }

  function scheduleRetry() {
    if (state.stopped || state.retryTimer) return;
    state.retryTimer = setTimeout(() => {
      state.retryTimer = null;
      connect();
    }, 5000);
  }

  function init() {
    const page = document.body.dataset.page;
    if (page === "login" || page === "register") return;
    ensureDom();
    // Restore notification history from cookie so it survives reloads.
    state.notifications = loadCookie();
    state.unread = state.notifications.filter(n => !n.read).length;
    updateBadge();
    connect();
    // If the user logs out in another tab / session expires, stop retrying quietly.
    document.addEventListener("visibilitychange", () => {
      if (!document.hidden && !state.ws && !state.stopped) connect();
    });
  }

  return { init, clearStored };
})();

document.addEventListener("DOMContentLoaded", () => Notifications.init());
