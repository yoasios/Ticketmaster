"use strict";

/* ---------- Explore Events ---------- */

async function initEventsPage() {
  renderNav("events");
  if (!(await Auth.requireLogin())) return;
  setupEventTabs();
  loadEvents("all");
}

async function loadEvents(tab = "all") {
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
      events.sort((a, b) => {
        const dateA = new Date(a.event_date || 0);
        const dateB = new Date(b.event_date || 0);
        return dateB - dateA;
      });
    } else if (tab === "upcoming") {
      events.sort((a, b) => {
        const dateA = new Date(a.event_date || 0);
        const dateB = new Date(b.event_date || 0);
        return dateA - dateB;
      });
    } else {
      events.sort((a, b) => {
        const dateA = new Date(a.event_date || 0);
        const dateB = new Date(b.event_date || 0);
        return dateB - dateA;
      });
    }

    if (!events.length) {
      list.replaceChildren(h("div", { class: "empty" },
        h("h3", {}, "No events found"),
        h("p", { class: "muted" }, "Check back later to see events hosted by other users.")));
      return;
    }
    list.replaceChildren(...events.map(eventItem));
  } catch (err) {
    list.replaceChildren();
    notify(box, "error", err.message);
  }
}

function eventItem(e) {
  const meta = (label, value) => h("div", {}, h("dt", {}, label), h("dd", {}, value === null || value === undefined || value === "" ? "—" : String(value)));

  const statusBadge = e.is_upcoming
    ? h("span", { class: "badge status-upcoming" }, "Upcoming")
    : h("span", { class: "badge status-past" }, "Past");

  const actions = h("div", { class: "row-actions" });

  // Add "Book seat" button if venue has seat capacity (55+) and event is upcoming
  if (e.venue_capacity && e.venue_capacity >= 55 && e.is_upcoming) {
    const bookSeat = h("a", { class: "btn btn-primary btn-sm", href: `book-seats.html?booking_id=${e.event_id}` }, "Book seat");
    actions.append(bookSeat);
  }

  // Add "View seats" button to see booked seats
  if (e.venue_capacity && e.venue_capacity >= 55) {
    const viewSeats = h("a", { class: "btn btn-outline btn-sm", href: `event-seats.html?booking_id=${e.event_id}` }, "View seats");
    actions.append(viewSeats);
  }

  return h("article", { class: "card item" },
    h("div", { class: "item-head" },
      h("div", {},
        h("h3", {}, e.event_name || "Untitled event"),
        h("p", { class: "muted" }, `Hosted by ${e.host_name || "Unknown"} at ${e.venue_name || "Unknown venue"}`)),
      statusBadge),
    e.event_description ? h("p", {}, e.event_description) : null,
    h("dl", { class: "meta" },
      meta("Venue", `${e.venue_name || "Unknown"} (${e.venue_location || "Unknown"})`),
      meta("Category", e.venue_category),
      meta("Capacity", e.venue_capacity),
      meta("Event Date", formatDate(e.event_date)),
      meta("Entry Time", formatTime(e.entry_time)),
      meta("Duration", `${e.duration_hours} h`),
      meta("Venue Rate", `${formatMoney(e.venue_price_per_hour)} / hr`),
      meta("Total Price", formatMoney(e.total_price)),
      meta("Event ID", e.event_id),
      meta("Host ID", e.host_id)),
    actions);
}

// Tab switching
function setupEventTabs() {
  const tabs = document.querySelectorAll(".tab");
  tabs.forEach(tab => {
    tab.addEventListener("click", () => {
      // Update active tab
      tabs.forEach(t => {
        t.classList.remove("active");
        t.setAttribute("aria-selected", "false");
      });
      tab.classList.add("active");
      tab.setAttribute("aria-selected", "true");

      // Load events for selected tab
      const tabType = tab.dataset.tab;
      loadEvents(tabType);
    });
  });
}
