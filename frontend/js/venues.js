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
  return h("article", { class: "card venue-card" },
    h("div", { class: "card-body" },
      h("span", { class: "badge" }, v.category || "Uncategorized"),
      h("h3", {}, h("a", { href: `venue.html?id=${encodeURIComponent(v.venue_id)}` }, v.name)),
      h("p", { class: "muted" }, v.location || "Location not listed"),
      h("p", { class: "desc" }, v.description || ""),
      h("div", { class: "card-foot" },
        h("strong", {}, `${formatMoney(v.price_per_hour)} / hr`),
        h("span", { class: "muted" }, `Up to ${v.max_capacity} guests`))));
}

/* ---------- Venue detail ---------- */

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
