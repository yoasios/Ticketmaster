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
  const actions = h("div", { class: "row-actions" });

  if (b.status === "confirmed") {
    const cancel = h("button", { class: "btn btn-danger btn-sm", type: "button" }, "Cancel booking");
    cancel.addEventListener("click", async () => {
      if (!window.confirm(`Cancel booking #${b.booking_id}?`)) return;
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
  }

  return h("article", { class: "card item" },
    h("div", { class: "item-head" },
      h("div", {}, h("h3", {}, b.event_name || "Untitled event"), h("p", { class: "muted" }, `${b.venue_name || "Unknown venue"} · ${b.venue_location || "Unknown location"}`)),
      h("span", { class: `badge status-${b.status}` }, b.status)),
    b.description ? h("p", {}, b.description) : null,
    h("dl", { class: "meta" },
      meta("Date", formatDate(b.date)),
      meta("Entry time", formatTime(b.entry_time)),
      meta("Duration", b.duration_hours === null || b.duration_hours === undefined ? null : `${b.duration_hours} h`),
      meta("Guests", b.how_many_people),
      meta("Rate", b.venue_price_per_hour === null || b.venue_price_per_hour === undefined ? null : `${formatMoney(b.venue_price_per_hour)} / hr`),
      meta("Total", formatMoney(b.total_price)),
      meta("Booking ID", b.booking_id)),
    actions);
}
