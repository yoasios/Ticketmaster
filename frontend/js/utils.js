"use strict";

const $ = (selector, root = document) => root.querySelector(selector);

// Safe DOM builder: all text goes through text nodes, never innerHTML.
function h(tag, attrs = {}, ...children) {
  const node = document.createElement(tag);
  for (const [key, value] of Object.entries(attrs || {})) {
    if (value === null || value === undefined || value === false) continue;
    if (key === "class") node.className = value;
    else if (key.startsWith("on") && typeof value === "function") node.addEventListener(key.slice(2), value);
    else node.setAttribute(key, value === true ? "" : value);
  }
  for (const child of children.flat()) {
    if (child === null || child === undefined || child === false) continue;
    node.append(child.nodeType ? child : document.createTextNode(String(child)));
  }
  return node;
}

function formatMoney(value) {
  const n = Number(value);
  return Number.isFinite(n)
    ? "$" + n.toLocaleString(undefined, { minimumFractionDigits: 2, maximumFractionDigits: 2 })
    : "—";
}

/* Parse date strings as local time, not UTC. Handles YYYY-MM-DD and YYYY-MM-DD HH:mm:ss. */
function parseLocalDate(iso) {
  if (!iso) return null;
  if (iso.includes("T")) return new Date(iso); // full ISO with 'T', keep as-is
  if (iso.includes(" ")) {
    const [datePart, timePart] = iso.split(" ");
    const [y, m, d] = datePart.split("-").map(Number);
    const [hh, mm, ss] = timePart.split(":").map(Number);
    return new Date(y, m - 1, d, hh, mm, ss || 0);
  }
  // date-only YYYY-MM-DD: treat as local midnight
  const [y, m, d] = iso.split("-").map(Number);
  return new Date(y, m - 1, d);
}

function formatDate(iso) {
  if (!iso) return "—";
  const d = parseLocalDate(iso);
  return isNaN(d) ? String(iso) : d.toLocaleDateString(undefined, { year: "numeric", month: "short", day: "numeric" });
}

function formatTime(iso) {
  if (!iso) return "—";
  const d = parseLocalDate(iso);
  return isNaN(d) ? String(iso) : d.toLocaleTimeString(undefined, { hour: "2-digit", minute: "2-digit" });
}

function formatDateTime(iso) {
  if (!iso) return "—";
  const d = parseLocalDate(iso);
  return isNaN(d) ? String(iso) : d.toLocaleString(undefined, { year: "numeric", month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
}

// type: "error" | "success" | "info"
function notify(container, type, text) {
  container.replaceChildren(h("div", { class: `alert ${type}` }, text));
}

function setBusy(button, busy, label) {
  if (busy) {
    button.dataset.label = button.dataset.label || button.textContent;
    button.disabled = true;
    if (label) button.textContent = label;
  } else {
    button.disabled = false;
    if (button.dataset.label) button.textContent = button.dataset.label;
  }
}

function renderNav(active) {
  const loggedOut = active === "login" || active === "register";
  const links = loggedOut
    ? [["login.html", "Log in", "login"], ["register.html", "Sign up", "register"]]
    : [["index.html", "Browse venues", "home"], ["explore-events.html", "Explore events", "events"], ["my-bookings.html", "My bookings", "bookings"], ["my-seat-bookings.html", "My seat bookings", "seat-bookings"], ["my-venues.html", "My venues", "venues"]];

  const nav = h("nav", { class: "nav", "aria-label": "Main" },
    links.map(([href, label, key]) =>
      h("a", { href, class: key === active ? "active" : null, "aria-current": key === active ? "page" : null }, label)));
  if (!loggedOut) {
    nav.append(h("button", { class: "btn btn-ghost btn-sm", type: "button", onclick: () => Auth.logout() }, "Log out"));
  }
  $("#site-header").replaceChildren(
    h("div", { class: "container header-inner" }, h("a", { class: "brand", href: "index.html" }, "Venue Booker"), nav));
}
