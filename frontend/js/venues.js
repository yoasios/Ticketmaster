"use strict";

const homeState = { q: "", category: "", minPrice: "", maxPrice: "", skip: 0, limit: 12 };

async function initHomePage() {
  renderNav("home");
  if (!(await Auth.requireLogin())) return;

  const form = $("#filters");
  form.addEventListener("submit", e => {
    e.preventDefault();
    homeState.q = form.elements.q.value.trim();
    homeState.category = form.elements.category.value.trim();
    homeState.minPrice = form.elements.min_price.value;
    homeState.maxPrice = form.elements.max_price.value;
    homeState.skip = 0;
    loadVenues();
  });
  form.addEventListener("reset", () => {
    setTimeout(() => {
      Object.assign(homeState, { q: "", category: "", minPrice: "", maxPrice: "", skip: 0 });
      loadVenues();
    }, 0);
  });
  $("#prev").addEventListener("click", () => {
    homeState.skip = Math.max(0, homeState.skip - homeState.limit);
    loadVenues();
  });
  $("#next").addEventListener("click", () => {
    homeState.skip += homeState.limit;
    loadVenues();
  });

  loadVenues();
}

async function loadVenues() {
  const grid = $("#venue-grid");
  const box = $("#page-alert");
  const s = homeState;
  box.replaceChildren();
  grid.replaceChildren(h("p", { class: "muted" }, "Loading venues…"));
  grid.setAttribute("aria-busy", "true");

  try {
    let data;
    if (s.q) {
      data = await Api.searchVenues({
        q: s.q, category: s.category, min_price: s.minPrice, max_price: s.maxPrice, skip: s.skip, limit: s.limit
      });
    } else {
      data = await Api.exploreVenues({ category: s.category, skip: s.skip, limit: s.limit });
      if (s.minPrice !== "" || s.maxPrice !== "") {
        notify(box, "info", "Price filters only apply when you also enter a search term.");
      }
    }
    renderVenues(data);
  } catch (err) {
    grid.replaceChildren();
    $("#pager").hidden = true;
    notify(box, "error", err.message);
  } finally {
    grid.removeAttribute("aria-busy");
  }
}

function renderVenues(data) {
  const grid = $("#venue-grid");
  const venues = Array.isArray(data && data.venues) ? data.venues : [];
  const total = Number(data && data.total) || 0;
  const skip = Number(data && data.skip) || 0;

  if (!venues.length) {
    grid.replaceChildren(h("div", { class: "empty" },
      h("h3", {}, "No venues found"),
      h("p", { class: "muted" }, "Try a different search term or clear the filters.")));
  } else {
    grid.replaceChildren(...venues.map(venueCard));
  }

  $("#pager").hidden = total === 0 && skip === 0;
  $("#pager-info").textContent = venues.length
    ? `Showing ${skip + 1}–${skip + venues.length} of ${total}`
    : `0 of ${total}`;
  $("#prev").disabled = skip === 0;
  $("#next").disabled = !(data && data.has_more);
}

function venueCard(v) {
  const detailHref = `venue.html?id=${encodeURIComponent(v.venue_id)}`;
  return h("article", {
    class: "card venue-card clickable",
    tabindex: "0",
    role: "link",
    "aria-label": `Open venue: ${v.name || "Venue"}`,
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
    h("div", { class: "card-body" },
      h("span", { class: "badge" }, v.category || "Uncategorized"),
      h("h3", {}, h("a", { href: `venue.html?id=${encodeURIComponent(v.venue_id)}` }, v.name)),
      h("p", { class: "muted" }, v.location || "Location not listed"),
      h("p", { class: "desc" }, v.description || ""),
      h("div", { class: "card-foot" },
        h("strong", {}, `${formatMoney(v.price_per_hour)} / hr`),
        h("span", { class: "muted" }, v.max_capacity ? `Up to ${v.max_capacity} guests` : "Capacity not listed"),
        h("span", { class: "row-actions" },
          h("a", { class: "btn btn-outline btn-sm", href: `venue-detail.html?venue_id=${encodeURIComponent(v.venue_id)}` }, "Details"),
          h("a", { class: "btn btn-primary btn-sm", href: `venue.html?id=${encodeURIComponent(v.venue_id)}` }, "Book venue")))));
}

/* ---------- Venue detail page ---------- */

async function initVenueDetailPage() {
  renderNav("home");
  const urlParams = new URLSearchParams(location.search);
  const venueId = urlParams.get("venue_id");
  if (!venueId) {
    notify($("#page-alert"), "error", "No venue ID provided.");
    return;
  }
  loadVenueDetail(venueId);
}

async function loadVenueDetail(venueId) {
  const detailSection = $("#venue-detail");
  const box = $("#page-alert");
  detailSection.replaceChildren(h("p", { class: "muted" }, "Loading venue…"));

  try {
    const venue = await Api.getVenue(venueId);
    renderVenueDetailNew(venue);
    loadVenueBookings(venueId);
    setVenueBreadcrumb(venue);
  } catch (err) {
    detailSection.replaceChildren();
    notify(box, "error", err.message);
  }
}

function setVenueBreadcrumb(venue) {
  const bc = $("#venue-breadcrumb");
  if (!bc) return;
  bc.replaceChildren(
    h("a", { href: "index.html" }, "Browse venues"),
    " / ",
    h("span", { class: "current", "aria-current": "page" }, venue.name || "Venue"),
    " / ",
    h("a", { href: `venue.html?id=${encodeURIComponent(venue.venue_id)}` }, "Book this venue")
  );
}

function renderVenueDetailNew(venue) {
  const meta = (label, value) => h("div", {}, h("dt", {}, label), h("dd", {}, value === null || value === undefined || value === "" ? "—" : String(value)));
  const exploreLink = (label, params, text) =>
    h("div", {}, h("dt", {}, label), h("dd", {},
      h("a", { href: "explore-events.html?" + new URLSearchParams(params).toString() }, text)));

  const detailSection = $("#venue-detail");
  detailSection.replaceChildren(
    h("div", { class: "item-head" },
      h("h2", {}, venue.name),
      h("a", { class: "btn btn-primary btn-sm", href: `venue.html?id=${encodeURIComponent(venue.venue_id)}` }, "Book this venue")),
    h("p", { class: "muted" }, venue.description || "No description"),
    h("dl", { class: "meta" },
      venue.location
        ? exploreLink("Location", { location: venue.location }, venue.location)
        : meta("Location", null),
      venue.category
        ? exploreLink("Category", { category: venue.category }, venue.category)
        : meta("Category", null),
      meta("Status", venue.status),
      meta("Price per hour", formatMoney(venue.price_per_hour)),
      meta("Max capacity", venue.max_capacity),
      meta("Front seats", venue.front_seats),
      meta("Middle seats", venue.middle_seats),
      meta("Back seats", venue.back_seats),
      meta("Created at", formatDateTime(venue.created_at))
    )
  );
}


async function loadVenueBookings(venueId) {
  const bookingsSection = $("#venue-bookings");
  const bookingsList = $("#bookings-list");

  try {
    const data = await Api.venueBookings(venueId);
    const bookings = Array.isArray(data && data.bookings)
      ? data.bookings
      : (Array.isArray(data) ? data : []);

    if (!bookings.length) {
      bookingsSection.hidden = true;
      return;
    }

    bookingsSection.hidden = false;

    bookingsList.replaceChildren(...bookings.map(booking => {
      return h("div", { class: "item" },
        h("div", { class: "item-head" },
          h("div", {},
            h("h3", {}, booking.booking_id
              ? h("a", { href: `event-detail.html?booking_id=${booking.booking_id}` }, booking.event_name || "Untitled event")
              : (booking.event_name || "Untitled event")),
            h("p", { class: "muted" }, formatDate(booking.date))
          ),
          h("span", { class: `badge status-${booking.status}` }, booking.status)
        ),
        h("p", {}, booking.description || ""),
        h("dl", { class: "meta" },
          h("div", {}, h("dt", {}, "Date"), h("dd", {}, formatDate(booking.date))),
          h("div", {}, h("dt", {}, "Entry time"), h("dd", {}, formatTime(booking.entry_time))),
          h("div", {}, h("dt", {}, "Duration"), h("dd", {}, booking.duration_hours ? `${booking.duration_hours} h` : "—")),
          h("div", {}, h("dt", {}, "Total price"), h("dd", {}, formatMoney(booking.total_price)))
        )
      );
    }));

  } catch (err) {
    // 404 is expected for viewers who don't own the venue — bookings section simply stays hidden.
    if (err.status !== 404) console.error("Failed to load venue bookings:", err);
  }
}

/* ---------- Venue page (booking form) ---------- */

async function initVenuePage() {
  renderNav("home");
  if (!(await Auth.requireLogin())) return;

  const box = $("#page-alert");
  const id = new URLSearchParams(location.search).get("id");
  if (!id || !/^\d+$/.test(id)) {
    $("#venue-detail").replaceChildren();
    notify(box, "error", "No venue selected. Go back and pick a venue from the list.");
    return;
  }

  try {
    const venue = await Api.getVenue(id);
    document.title = `${venue.name} – Venue Booker`;
    renderVenueDetail(venue);
    mountBookingForm(venue);
    // Set venue detail link
    const detailLink = $("#view-detail-link");
    if (detailLink) {
      detailLink.href = `venue-detail.html?venue_id=${id}`;
    }
  } catch (err) {
    $("#venue-detail").replaceChildren();
    notify(box, "error", err.message);
  }
}

function renderVenueDetail(v) {
  const stat = (label, value) =>
    h("div", { class: "stat" }, h("dt", {}, label), h("dd", {}, value === null || value === undefined ? "—" : String(value)));

  $("#venue-detail").replaceChildren(
    h("div", { class: "badges" },
      h("span", { class: "badge" }, v.category || "Uncategorized"),
      h("span", { class: `badge status-${v.status}` }, v.status)),
    h("h1", {}, v.name),
    h("p", { class: "muted" }, v.location || "Location not listed"),
    h("p", {}, v.description || "No description provided."),
    h("dl", { class: "stats" },
      stat("Price per hour", formatMoney(v.price_per_hour)),
      stat("Max capacity", v.max_capacity),
      stat("Front seats", v.front_seats),
      stat("Middle seats", v.middle_seats),
      stat("Back seats", v.back_seats)));
}
