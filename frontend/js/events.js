"use strict";

/* ---------- Explore Events ---------- */

const eventState = { q: "", category: "", location: "", date: "", minPrice: "", maxPrice: "" };
let eventCache = { tab: null, events: [] };
let currentTab = "all";

async function initEventsPage() {
  renderNav("events");
  if (!(await Auth.requireLogin())) return;

  // Pre-fill filters from URL params (facet links, shared URLs)
  const params = new URLSearchParams(location.search);
  const form = $("#event-filters");
  for (const key of ["q", "category", "location", "date", "min_price", "max_price"]) {
    const el = form.elements[key];
    if (el && params.get(key)) el.value = params.get(key);
  }
  syncEventStateFromForm();

  form.addEventListener("submit", e => {
    e.preventDefault();
    syncEventStateFromForm();
    syncEventUrl();
    renderFilteredEvents();
  });
  form.addEventListener("reset", () => {
    setTimeout(() => {
      for (const key of Object.keys(eventState)) eventState[key] = "";
      syncEventUrl();
      renderFilteredEvents();
    }, 0);
  });

  setupEventTabs();
  loadEvents("all");
}

function syncEventStateFromForm() {
  const form = $("#event-filters");
  if (!form) return;
  eventState.q = form.elements.q.value.trim();
  eventState.category = form.elements.category.value;
  eventState.location = form.elements.location.value.trim();
  eventState.date = form.elements.date.value;
  eventState.minPrice = form.elements.min_price.value;
  eventState.maxPrice = form.elements.max_price.value;
}

function syncEventUrl() {
  const params = new URLSearchParams();
  if (eventState.q) params.set("q", eventState.q);
  if (eventState.category) params.set("category", eventState.category);
  if (eventState.location) params.set("location", eventState.location);
  if (eventState.date) params.set("date", eventState.date);
  if (eventState.minPrice !== "") params.set("min_price", eventState.minPrice);
  if (eventState.maxPrice !== "") params.set("max_price", eventState.maxPrice);
  const qs = params.toString();
  history.replaceState(null, "", location.pathname + (qs ? "?" + qs : ""));
}

// Set a single facet filter (used by clickable card metadata) and re-render.
function setEventFilter(field, value) {
  const form = $("#event-filters");
  const keyMap = { q: "q", category: "category", location: "location", date: "date", minPrice: "min_price", maxPrice: "max_price" };
  const inputName = keyMap[field] || field;
  const input = form && form.elements[inputName];
  if (input) input.value = value;
  syncEventStateFromForm();
  syncEventUrl();
  renderFilteredEvents();
  $("#event-list").scrollIntoView({ behavior: "smooth", block: "start" });
}

function eventFiltersActive() {
  return Object.values(eventState).some(v => v !== "" && v !== null && v !== undefined);
}

function matchesEventFilters(e) {
  const s = eventState;
  if (s.q) {
    const hay = [e.event_name, e.venue_name, e.venue_location, e.host_name, e.event_description]
      .filter(Boolean).join(" ").toLowerCase();
    if (!hay.includes(s.q.toLowerCase())) return false;
  }
  if (s.category && (e.venue_category || "").toLowerCase() !== s.category.toLowerCase()) return false;
  if (s.location && !(e.venue_location || "").toLowerCase().includes(s.location.toLowerCase())) return false;
  if (s.date && e.event_date !== s.date) return false;
  const price = Number(e.venue_price_per_hour);
  if (s.minPrice !== "" && (!Number.isFinite(price) || price < Number(s.minPrice))) return false;
  if (s.maxPrice !== "" && (!Number.isFinite(price) || price > Number(s.maxPrice))) return false;
  return true;
}

function renderFilteredEvents() {
  const list = $("#event-list");
  const filtered = eventCache.events.filter(matchesEventFilters);
  const count = $("#event-count");

  if (count) {
    count.textContent = eventFiltersActive()
      ? `Showing ${filtered.length} of ${eventCache.events.length} events`
      : `${eventCache.events.length} event${eventCache.events.length === 1 ? "" : "s"}`;
  }

  if (!filtered.length) {
    list.replaceChildren(h("div", { class: "empty" },
      h("h3", {}, eventFiltersActive() ? "No events match your filters" : "No events found"),
      h("p", { class: "muted" }, eventFiltersActive()
        ? "Try a different search term or clear the filters."
        : "Check back later to see events hosted by other users."),
      eventFiltersActive() ? h("button", {
        class: "btn btn-outline btn-sm", type: "button",
        onclick: () => {
          const form = $("#event-filters");
          form.reset();
          for (const key of Object.keys(eventState)) eventState[key] = "";
          syncEventUrl();
          renderFilteredEvents();
        }
      }, "Clear filters") : null));
    return;
  }
  list.replaceChildren(...filtered.map(eventItem));
}

async function loadEvents(tab = "all") {
  currentTab = tab;
  const list = $("#event-list");
  const box = $("#page-alert");
  list.replaceChildren(h("p", { class: "muted" }, "Loading events…"));

  try {
    let data;
    if (tab === "upcoming") {
      data = await Api.exploreUpcomingEvents();
    } else if (tab === "past") {
      data = await Api.explorePastEvents();
    } else {
      data = await Api.exploreEvents();
    }

    const events = Array.isArray(data && data.events) ? [...data.events] : [];

    if (tab === "all") {
      events.sort((a, b) => new Date(b.event_date || 0) - new Date(a.event_date || 0));
    } else if (tab === "upcoming") {
      events.sort((a, b) => new Date(a.event_date || 0) - new Date(b.event_date || 0));
    } else {
      events.sort((a, b) => new Date(b.event_date || 0) - new Date(a.event_date || 0));
    }

    eventCache = { tab, events };
    renderFilteredEvents();
  } catch (err) {
    list.replaceChildren();
    notify(box, "error", err.message);
  }
}

// A clickable metadata value that applies a filter when clicked.
function facet(label, field, value, display) {
  if (value === null || value === undefined || value === "") return h("div", {}, h("dt", {}, label), h("dd", {}, "—"));
  return h("div", {},
    h("dt", {}, label),
    h("dd", {}, h("button", {
      class: "facet", type: "button",
      title: `Filter events by ${label.toLowerCase()}: ${display}`,
      onclick: () => setEventFilter(field, value)
    }, display)));
}

function eventItem(e) {
  const meta = (label, value) => h("div", {}, h("dt", {}, label), h("dd", {}, value === null || value === undefined || value === "" ? "—" : String(value)));
  const metaLink = (label, href, text) =>
    h("div", {}, h("dt", {}, label), h("dd", {}, h("a", { href }, text)));

  const statusBadge = e.is_upcoming
    ? h("span", { class: "badge status-upcoming" }, "Upcoming")
    : h("span", { class: "badge status-past" }, "Past");

  const detailHref = `event-detail.html?booking_id=${e.event_id}`;
  const venueHref = e.venue_id ? `venue-detail.html?venue_id=${encodeURIComponent(e.venue_id)}` : null;

  const actions = h("div", { class: "row-actions" });
  actions.append(h("a", { class: "btn btn-primary btn-sm", href: detailHref }, "View event"));

  if (e.venue_capacity && e.venue_capacity >= 55 && e.is_upcoming) {
    actions.append(h("a", { class: "btn btn-primary btn-sm", href: `book-seats.html?booking_id=${e.event_id}` }, "Book seats"));
  }
  if (e.venue_capacity && e.venue_capacity >= 55) {
    actions.append(h("a", { class: "btn btn-outline btn-sm", href: `event-seats.html?booking_id=${e.event_id}` }, "View seats"));
  }

  const venueText = `${e.venue_name || "Unknown venue"}${e.venue_location ? ` (${e.venue_location})` : ""}`;

  const card = h("article", {
    class: "card item compact clickable",
    tabindex: "0",
    role: "link",
    "aria-label": `Open event: ${e.event_name || "Untitled event"}`,
    onclick: ev => {
      if (ev.target.closest("a,button,input,select,textarea,label,form")) return;
      if (window.getSelection && window.getSelection().toString()) return;
      location.href = detailHref;
    },
    onkeydown: ev => {
      if (ev.key === "Enter" && !ev.target.closest("a,button,input,select,textarea")) {
        location.href = detailHref;
      }
    }
  },
    h("div", { class: "item-head" },
      h("div", {},
        h("h3", {}, h("a", { href: detailHref }, e.event_name || "Untitled event")),
        h("p", { class: "muted" },
          "Hosted by ", e.host_name || "Unknown",
          " at ", venueHref ? h("a", { href: venueHref }, e.venue_name || "Unknown venue") : (e.venue_name || "Unknown venue"))),
      statusBadge),
    e.event_description ? h("p", { class: "desc" }, e.event_description) : null,
    h("dl", { class: "meta compact" },
      venueHref ? metaLink("Venue", venueHref, venueText) : meta("Venue", venueText),
      facet("Category", "category", e.venue_category, e.venue_category),
      meta("Capacity", e.venue_capacity),
      facet("Event date", "date", e.event_date, formatDate(e.event_date)),
      facet("Location", "location", e.venue_location, e.venue_location),
      meta("Entry time", formatTime(e.entry_time)),
      meta("Duration", e.duration_hours === null || e.duration_hours === undefined ? null : `${e.duration_hours} h`),
      meta("Venue rate", e.venue_price_per_hour === null || e.venue_price_per_hour === undefined ? null : `${formatMoney(e.venue_price_per_hour)} / hr`),
      meta("Total price", e.total_price === null || e.total_price === undefined ? null : formatMoney(e.total_price)),
      metaLink("Event ID", detailHref, String(e.event_id))),
    actions);

  return card;
}

// Tab switching
function setupEventTabs() {
  const tabs = document.querySelectorAll(".tab");
  tabs.forEach(tab => {
    tab.addEventListener("click", () => {
      tabs.forEach(t => {
        t.classList.remove("active");
        t.setAttribute("aria-selected", "false");
      });
      tab.classList.add("active");
      tab.setAttribute("aria-selected", "true");

      currentTab = tab.dataset.tab;
      loadEvents(currentTab);
    });
  });
}
