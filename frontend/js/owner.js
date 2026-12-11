"use strict";

let myVenues = [];
let editingVenue = null;

const NUMERIC_FIELDS = ["price_per_hour", "max_capacity", "front_seats", "middle_seats", "back_seats"];
const TEXT_FIELDS = ["name", "description", "location", "category", "status"];
const SEAT_FIELDS = ["front_seats", "middle_seats", "back_seats"];
const SEAT_FIELD_WRAPPERS = {
  front_seats: "front-seat-field",
  middle_seats: "middle-seat-field",
  back_seats: "back-seat-field"
};
const SEAT_SECTION_MIN_CAPACITY = 55;

async function initMyVenuesPage() {
  renderNav("venues");
  if (!(await Auth.requireLogin())) return;

  $("#new-venue-btn").addEventListener("click", () => openVenueForm(null));
  $("#cancel-form").addEventListener("click", closeVenueForm);
  $("#venue-form").addEventListener("submit", submitVenueForm);
  $("#max_capacity").addEventListener("input", syncSeatBreakdownFields);
  loadMyVenues();
}

async function loadMyVenues() {
  const list = $("#my-venue-list");
  list.replaceChildren(h("p", { class: "muted" }, "Loading your venues…"));
  try {
    const data = await Api.viewMyVenues();
    myVenues = Array.isArray(data) ? data : [];
    if (!myVenues.length) {
      list.replaceChildren(h("div", { class: "empty" },
        h("h3", {}, "You haven't listed a venue yet"),
        h("p", { class: "muted" }, "Adding your first venue makes your account a venue owner account.")));
      return;
    }
    list.replaceChildren(...myVenues.map(myVenueItem));
  } catch (err) {
    list.replaceChildren();
    notify($("#page-alert"), "error", err.message);
  }
}

function myVenueItem(v) {
  const meta = (label, value) => h("div", {}, h("dt", {}, label), h("dd", {}, value === null || value === undefined ? "—" : String(value)));
  const detailHref = `venue-detail.html?venue_id=${encodeURIComponent(v.venue_id)}`;
  return h("article", { class: "card item" },
    h("div", { class: "item-head" },
      h("div", {},
        h("h3", {}, h("a", { href: detailHref }, v.name)),
        h("p", { class: "muted" }, `${v.location || "—"} · ${v.category || "Uncategorized"}`)),
      h("span", { class: `badge status-${v.status}` }, v.status)),
    v.description ? h("p", { class: "desc" }, v.description) : null,
    h("dl", { class: "meta compact" },
      meta("Price", `${formatMoney(v.price_per_hour)} / hr`),
      meta("Capacity", v.max_capacity),
      meta("Front / middle / back", [v.front_seats, v.middle_seats, v.back_seats]
        .map(n => n === null || n === undefined ? "—" : n).join(" / ")),
      h("div", {}, h("dt", {}, "Venue ID"), h("dd", {}, h("a", { href: detailHref }, v.venue_id)))),
    h("div", { class: "row-actions" },
      h("a", { class: "btn btn-outline btn-sm", href: detailHref }, "Public page"),
      h("button", { class: "btn btn-outline btn-sm", type: "button", onclick: () => openVenueForm(v) }, "Edit venue"),
      h("button", { class: "btn btn-outline btn-sm", type: "button", onclick: () => showVenueBookings(v) }, "View bookings")));
}

function venueCapacityRequiresSeatBreakdown(capacity) {
  return Number.isFinite(capacity) && capacity >= SEAT_SECTION_MIN_CAPACITY;
}

function syncSeatBreakdownFields() {
  const capacity = Number($("#venue-form").elements.max_capacity.value);
  const required = venueCapacityRequiresSeatBreakdown(capacity);
  for (const field of SEAT_FIELDS) {
    const input = $("#venue-form").elements[field];
    $(`#${SEAT_FIELD_WRAPPERS[field]}`).hidden = !required;
    input.disabled = !required;
    input.required = required;
  }
  $("#seat-breakdown-note").hidden = !required;
}

function openVenueForm(venue) {
  editingVenue = venue;
  const form = $("#venue-form");
  form.reset();
  $("#form-title").textContent = venue ? `Edit ${venue.name}` : "Add a venue";
  $("#save-btn").textContent = venue ? "Save changes" : "Add venue";
  $("#form-alert").replaceChildren();
  if (venue) {
    for (const key of [...TEXT_FIELDS, ...NUMERIC_FIELDS]) {
      form.elements[key].value = venue[key] === null || venue[key] === undefined ? "" : venue[key];
    }
  } else {
    form.elements.status.value = "active";
  }
  syncSeatBreakdownFields();
  $("#form-section").hidden = false;
  $("#form-section").scrollIntoView({ behavior: "smooth", block: "start" });
  form.elements.name.focus();
}

function closeVenueForm() {
  editingVenue = null;
  $("#form-section").hidden = true;
}

async function submitVenueForm(e) {
  e.preventDefault();
  const form = e.currentTarget;
  if (!form.reportValidity()) return;

  const box = $("#form-alert");
  const btn = $("#save-btn");
  const f = form.elements;

  const capacity = Number(f.max_capacity.value);
  const requiresSeatBreakdown = venueCapacityRequiresSeatBreakdown(capacity);
  const payloadFields = [
    ...TEXT_FIELDS,
    ...NUMERIC_FIELDS.filter(key => !SEAT_FIELDS.includes(key) || requiresSeatBreakdown)
  ];

  const values = {};
  for (const key of TEXT_FIELDS) values[key] = f[key].value.trim();
  for (const key of NUMERIC_FIELDS) {
    if (SEAT_FIELDS.includes(key) && !requiresSeatBreakdown) continue;
    values[key] = f[key].value === "" ? null : Number(f[key].value);
  }

  if (requiresSeatBreakdown) {
    const seatCounts = SEAT_FIELDS.map(key => values[key]);
    if (seatCounts.some(count => count === null || !Number.isInteger(count) || count < 0)) {
      notify(box, "error", "Front, middle, and back seat counts must be whole numbers.");
      return;
    }
    if (seatCounts.reduce((total, count) => total + count, 0) !== capacity) {
      notify(box, "error", "Front + middle + back seats must equal max capacity.");
      return;
    }
  }

  box.replaceChildren();
  setBusy(btn, true, "Saving…");
  try {
    if (editingVenue) {
      // Send only the fields that changed (the update endpoint treats omitted fields as unchanged).
      const changes = {};
      for (const key of payloadFields) {
        const original = editingVenue[key];
        const same = NUMERIC_FIELDS.includes(key)
          ? (original === null || original === undefined ? null : Number(original)) === values[key]
          : String(original ?? "") === values[key];
        if (!same) changes[key] = values[key];
      }
      if (!Object.keys(changes).length) {
        notify(box, "info", "Nothing has changed.");
        setBusy(btn, false);
        return;
      }
      await Api.updateVenue(editingVenue.venue_id, changes);
      closeVenueForm();
      await loadMyVenues();
      notify($("#page-alert"), "success", "Venue updated.");
    } else {
      const res = await Api.addVenue(values);
      closeVenueForm();
      await loadMyVenues();
      notify($("#page-alert"), "success", `${res.message || "Venue added."} (venue ID ${res.venue_id})`);
    }
  } catch (err) {
    notify(box, "error", err.message);
  } finally {
    setBusy(btn, false);
  }
}

async function showVenueBookings(v) {
  const panel = $("#bookings-section");
  const body = $("#venue-bookings");
  $("#bookings-title").textContent = `Bookings for ${v.name}`;
  panel.hidden = false;
  body.replaceChildren(h("p", { class: "muted" }, "Loading bookings…"));
  panel.scrollIntoView({ behavior: "smooth", block: "start" });

  try {
    const data = await Api.venueBookings(v.venue_id);
    const rows = Array.isArray(data) ? data : (Array.isArray(data && data.bookings) ? data.bookings : []);
    if (!rows.length) {
      body.replaceChildren(h("p", { class: "muted" }, "No one has booked this venue yet."));
      return;
    }
    const head = ["ID", "Booked by", "Event", "Date", "Entry", "Hours", "Guests", "Total", "Status"];
    body.replaceChildren(h("div", { class: "table-wrap" }, h("table", {},
      h("thead", {}, h("tr", {}, head.map(t => h("th", { scope: "col" }, t)))),
      h("tbody", {}, rows.map(b => h("tr", {},
        h("td", {}, b.booking_id
          ? h("a", { href: `event-detail.html?booking_id=${b.booking_id}` }, b.booking_id)
          : b.booking_id),
        h("td", {}, b.booked_by),
        h("td", {}, b.event_name
          ? h("a", { href: `event-detail.html?booking_id=${b.booking_id}` }, b.event_name)
          : "—"),
        h("td", {}, formatDate(b.date)), h("td", {}, formatTime(b.entry_time)),
        h("td", {}, b.duration_hours ?? "—"), h("td", {}, b.how_many_people ?? "—"),
        h("td", {}, formatMoney(b.total_price)),
        h("td", {}, h("span", { class: `badge status-${b.status}` }, b.status))))))));
  } catch (err) {
    body.replaceChildren();
    notify(body, "error", err.message);
  }
}
