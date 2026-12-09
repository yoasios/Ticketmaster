"use strict";

/* ---------- Booking form on the venue page ---------- */

function mountBookingForm(venue) {
  const form = $("#booking-form");
  const fields = $("#booking-fields");
  const box = $("#booking-alert");
  const btn = $("#book-btn");
  const estimate = $("#estimate");

  if (venue.status !== "active") {
    notify(box, "info", `This venue is not open for booking right now (status: ${venue.status}).`);
    return;
  }

  fields.disabled = false;
  const today = new Date();
  const iso = `${today.getFullYear()}-${String(today.getMonth() + 1).padStart(2, "0")}-${String(today.getDate()).padStart(2, "0")}`;
  form.elements.date.min = iso;
  if (venue.max_capacity) form.elements.how_many_people.max = venue.max_capacity;

  // Show section pricing only for venues with 55+ capacity
  const sectionPricing = $("#section-pricing");
  if (venue.max_capacity && venue.max_capacity >= 55) {
    sectionPricing.hidden = false;
  }

  const updateEstimate = () => {
    const hours = Number(form.elements.how_long.value);
    estimate.textContent = hours > 0
      ? `Estimated total: ${formatMoney(Number(venue.price_per_hour) * hours)} (the server calculates the final price)`
      : "";
  };
  form.elements.how_long.addEventListener("input", updateEstimate);

  form.addEventListener("submit", async e => {
    e.preventDefault();
    if (!form.reportValidity()) return;

    const f = form.elements;
    const payload = {
      venue_id: Number(venue.venue_id),
      name_event: f.name_event.value.trim(),
      description: f.description.value.trim(),
      date: f.date.value,
      entry_time: f.date.value + " " + f.entry_time.value + ":00",
      how_long: Number(f.how_long.value)
    };
    if (f.how_many_people.value !== "") payload.how_many_people = Number(f.how_many_people.value);

    // Add section pricing if venue has 55+ capacity and values are provided
    if (venue.max_capacity && venue.max_capacity >= 55) {
      if (f.front_seat_price.value !== "") {
        const frontPrice = Number(f.front_seat_price.value);
        if (frontPrice < 0) {
          notify(box, "error", "Front seat price cannot be negative.");
          setBusy(btn, false);
          return;
        }
        payload.front_seat_price = frontPrice;
      }
      if (f.middle_seat_price.value !== "") {
        const middlePrice = Number(f.middle_seat_price.value);
        if (middlePrice < 0) {
          notify(box, "error", "Middle seat price cannot be negative.");
          setBusy(btn, false);
          return;
        }
        payload.middle_seat_price = middlePrice;
      }
      if (f.back_seat_price.value !== "") {
        const backPrice = Number(f.back_seat_price.value);
        if (backPrice < 0) {
          notify(box, "error", "Back seat price cannot be negative.");
          setBusy(btn, false);
          return;
        }
        payload.back_seat_price = backPrice;
      }
    }

    box.replaceChildren();
    setBusy(btn, true, "Booking…");
    try {
      const res = await Api.bookVenue(payload);
      box.replaceChildren(h("div", { class: "alert success" },
        h("strong", {}, res.message || "Venue booked."),
        h("div", {}, `Booking #${res.booking_id} · ${res.event_name} · ${res.booking_date} at ${res.entry_time}`),
        h("div", {}, `${res.duration_hours} h at ${formatMoney(res.venue_price_per_hour)}/h = ${formatMoney(res.total_price)}`),
        h("a", { href: "my-bookings.html" }, "View my bookings")));
      fields.disabled = true; // stop accidental duplicate submissions
    } catch (err) {
      notify(box, "error", err.message);
      setBusy(btn, false);
    }
  });
}

/* ---------- My bookings ---------- */

async function initMyBookingsPage() {
  renderNav("bookings");
  if (!(await Auth.requireLogin())) return;
  loadBookings();
}

async function loadBookings() {
  const list = $("#booking-list");
  const box = $("#page-alert");
  list.replaceChildren(h("p", { class: "muted" }, "Loading your bookings…"));

  try {
    const data = await Api.myBookings();
    const bookings = Array.isArray(data && data.bookings) ? [...data.bookings] : [];
    bookings.sort((a, b) => new Date(b.date) - new Date(a.date));

    if (!bookings.length) {
      list.replaceChildren(h("div", { class: "empty" },
        h("h3", {}, "No bookings yet"),
        h("p", { class: "muted" }, "Find a venue and book your first event."),
        h("a", { class: "btn btn-primary", href: "index.html" }, "Browse venues")));
      return;
    }
    list.replaceChildren(...bookings.map(bookingItem));
  } catch (err) {
    list.replaceChildren();
    notify(box, "error", err.message);
  }
}

function bookingItem(b) {
  const meta = (label, value) => h("div", {}, h("dt", {}, label), h("dd", {}, value === null || value === undefined || value === "" ? "—" : String(value)));
  const metaLink = (label, href, text) =>
    h("div", {}, h("dt", {}, label), h("dd", {}, h("a", { href }, text)));
  const actions = h("div", { class: "row-actions" });
  const detailHref = `event-detail.html?booking_id=${b.booking_id}`;
  const venueHref = b.venue_id ? `venue-detail.html?venue_id=${encodeURIComponent(b.venue_id)}` : null;

  actions.append(h("a", { class: "btn btn-outline btn-sm", href: detailHref }, "View event"));

  if (b.status === "confirmed") {
    // Update event button
    const update = h("a", { class: "btn btn-outline btn-sm", href: `update-event.html?booking_id=${b.booking_id}` }, "Update event");
    actions.append(update);

    // Cancel booking button
    const cancel = h("button", { class: "btn btn-danger btn-sm", type: "button" }, "Cancel booking");
    cancel.addEventListener("click", async () => {
      if (!window.confirm(`Cancel booking #${b.booking_id}? This will also cancel all seat bookings for this event.`)) return;
      setBusy(cancel, true, "Cancelling…");
      try {
        const res = await Api.cancelBooking(b.booking_id);
        await loadBookings();
        notify($("#page-alert"), "success", (res && res.message) || "Booking cancelled.");
      } catch (err) {
        notify($("#page-alert"), "error", err.message);
        setBusy(cancel, false);
      }
    });
    actions.append(cancel);

    // Add "View seats" button if venue has seat capacity (55+)
    if (b.venue_max_capacity && b.venue_max_capacity >= 55) {
      const viewSeats = h("a", { class: "btn btn-outline btn-sm", href: `event-seats.html?booking_id=${b.booking_id}` }, "View seats");
      actions.append(viewSeats);
      const bookSeats = h("a", { class: "btn btn-primary btn-sm", href: `book-seats.html?booking_id=${b.booking_id}` }, "Book seats");
      actions.append(bookSeats);
    }
  }

  return h("article", { class: "card item" },
    h("div", { class: "item-head" },
      h("div", {},
        h("h3", {}, h("a", { href: detailHref }, b.event_name || "Untitled event")),
        h("p", { class: "muted" },
          venueHref ? h("a", { href: venueHref }, b.venue_name || "Unknown venue") : (b.venue_name || "Unknown venue"),
          ` · ${b.venue_location || "Unknown location"}`)),
      h("span", { class: `badge status-${b.status}` }, b.status)),
    b.description ? h("p", { class: "desc" }, b.description) : null,
    h("dl", { class: "meta compact" },
      meta("Date", formatDate(b.date)),
      meta("Entry time", formatTime(b.entry_time)),
      meta("Duration", b.duration_hours === null || b.duration_hours === undefined ? null : `${b.duration_hours} h`),
      meta("Guests", b.how_many_people),
      meta("Rate", b.venue_price_per_hour === null || b.venue_price_per_hour === undefined ? null : `${formatMoney(b.venue_price_per_hour)} / hr`),
      meta("Total", formatMoney(b.total_price)),
      metaLink("Booking ID", detailHref, String(b.booking_id))),
    actions);
}

/* ---------- Update event page ---------- */

async function initUpdateEventPage() {
  renderNav("bookings");
  if (!(await Auth.requireLogin())) return;

  const bookingId = new URLSearchParams(location.search).get("booking_id");
  if (!bookingId) {
    notify($("#page-alert"), "error", "No booking ID provided.");
    return;
  }

  loadUpdateEventForm(bookingId);
}

async function loadUpdateEventForm(bookingId) {
  const form = $("#update-form");
  const fields = $("#update-fields");
  const box = $("#update-alert");
  const btn = $("#update-btn");

  box.replaceChildren(h("p", { class: "muted" }, "Loading event details…"));

  try {
    const data = await Api.myBookings();
    const bookings = Array.isArray(data && data.bookings) ? [...data.bookings] : [];
    const booking = bookings.find(b => b.booking_id === Number(bookingId));

    if (!booking) {
      box.replaceChildren();
      notify($("#page-alert"), "error", "Booking not found.");
      return;
    }

    if (booking.status !== "confirmed") {
      box.replaceChildren();
      notify($("#page-alert"), "error", `Cannot update event with status '${booking.status}'. Only confirmed events can be updated.`);
      return;
    }

    // Pre-fill form
    form.elements.name_event.value = booking.event_name || "";
    form.elements.description.value = booking.description || "";
    form.elements.how_many_people.value = booking.how_many_people || "";

    box.replaceChildren();
    fields.disabled = false;

    form.addEventListener("submit", async e => {
      e.preventDefault();
      if (!form.reportValidity()) return;

      const f = form.elements;
      const payload = {
        name_event: f.name_event.value.trim(),
        description: f.description.value.trim()
      };
      if (f.how_many_people.value !== "") payload.how_many_people = Number(f.how_many_people.value);

      box.replaceChildren();
      setBusy(btn, true, "Updating event…");
      try {
        const res = await Api.updateEvent(bookingId, payload);
        box.replaceChildren(h("div", { class: "alert success" },
          h("strong", {}, res.message || "Event updated."),
          h("a", { href: "my-bookings.html" }, "View my bookings")));
        fields.disabled = true;
      } catch (err) {
        notify(box, "error", err.message);
        setBusy(btn, false);
      }
    });
  } catch (err) {
    box.replaceChildren();
    notify($("#page-alert"), "error", err.message);
  }
}
