"use strict";

/* ---------- Event detail page ---------- */

async function initEventDetailPage() {
  renderNav("events");
  if (!(await Auth.requireLogin())) return;

  const bookingId = new URLSearchParams(location.search).get("booking_id");
  if (!bookingId || !/^\d+$/.test(bookingId)) {
    notify($("#page-alert"), "error", "No valid event (booking) ID provided.");
    $("#event-detail").replaceChildren();
    return;
  }
  loadEventDetail(bookingId);
}

function setEventBreadcrumb(label) {
  const bc = $("#event-breadcrumb");
  if (!bc) return;
  bc.replaceChildren(
    h("a", { href: "explore-events.html" }, "Explore events"),
    " / ",
    h("span", { class: "current", "aria-current": "page" }, label || "Event")
  );
}

async function loadEventDetail(bookingId) {
  const section = $("#event-detail");
  const box = $("#page-alert");
  section.replaceChildren(h("p", { class: "muted" }, "Loading event…"));

  try {
    const data = await Api.eventSeats(bookingId);
    const info = data.event_info || {};
    const seatBookings = Array.isArray(data && data.seat_bookings) ? data.seat_bookings : [];
    renderEventDetail(info, seatBookings, bookingId);
    setEventBreadcrumb(info.event_name || "Event");
    document.title = `${info.event_name || "Event"} – Venue Booker`;
  } catch (err) {
    section.replaceChildren();
    setEventBreadcrumb("Event not found");
    notify(box, "error", err.status === 404
      ? "This event could not be found. It may have been cancelled or removed."
      : err.message);
  }
}

function renderEventDetail(info, seatBookings, bookingId) {
  const section = $("#event-detail");
  const meta = (label, value) => h("div", {}, h("dt", {}, label), h("dd", {}, value === null || value === undefined || value === "" ? "—" : String(value)));
  const metaLink = (label, href, text) =>
    h("div", {}, h("dt", {}, label), h("dd", {}, h("a", { href }, text)));
  const exploreLink = (label, params, text) =>
    metaLink(label, "explore-events.html?" + new URLSearchParams(params).toString(), text);

  const canBookSeats = info.is_upcoming && info.status === "confirmed" &&
    info.venue_max_capacity && info.venue_max_capacity >= 55 && info.venue_status === "active";
  const hasSeatBooking = info.venue_max_capacity && info.venue_max_capacity >= 55;
  const seatsBooked = seatBookings.filter(s => s.status === "booked").length;

  const statusBadge = h("span", { class: `badge status-${info.is_upcoming ? "upcoming" : "past"}` },
    info.is_upcoming ? "Upcoming" : "Past");
  const bookingBadge = h("span", { class: `badge status-${info.status || "unknown"}` }, info.status || "unknown");

  const actions = h("div", { class: "row-actions" });
  if (canBookSeats) {
    actions.append(h("a", { class: "btn btn-primary btn-sm", href: `book-seats.html?booking_id=${bookingId}` }, "Book seats"));
  }
  if (hasSeatBooking) {
    actions.append(h("a", { class: "btn btn-outline btn-sm", href: `event-seats.html?booking_id=${bookingId}` }, "View seats"));
  }
  if (info.venue_id) {
    actions.append(h("a", { class: "btn btn-outline btn-sm", href: `venue-detail.html?venue_id=${encodeURIComponent(info.venue_id)}` }, "View venue"));
  }

  section.replaceChildren(
    h("div", { class: "item-head" },
      h("div", {},
        h("h2", {}, info.event_name || "Untitled event"),
        h("p", { class: "muted" },
          "Hosted by ", info.host_name || "Unknown",
          info.venue_id
            ? [" at ", h("a", { href: `venue-detail.html?venue_id=${encodeURIComponent(info.venue_id)}` }, info.venue_name || "Unknown venue")]
            : [" at ", info.venue_name || "Unknown venue"])),
      h("div", { class: "badges" }, bookingBadge, statusBadge)),
    info.event_description ? h("p", {}, info.event_description) : null,
    h("dl", { class: "meta compact" },
      meta("Venue", `${info.venue_name || "Unknown"}${info.venue_location ? ` (${info.venue_location})` : ""}`),
      info.venue_location
        ? exploreLink("Location", { location: info.venue_location }, info.venue_location)
        : meta("Location", null),
      info.venue_category
        ? exploreLink("Category", { category: info.venue_category }, info.venue_category)
        : meta("Category", null),
      meta("Capacity", info.venue_max_capacity),
      info.date
        ? exploreLink("Event date", { date: info.date }, formatDate(info.date))
        : meta("Event date", null),
      meta("Entry time", formatTime(info.entry_time)),
      meta("Duration", info.duration_hours ? `${info.duration_hours} h` : null),
      meta("Guests", info.how_many_people),
      meta("Venue rate", info.venue_price_per_hour === null || info.venue_price_per_hour === undefined ? null : `${formatMoney(info.venue_price_per_hour)} / hr`),
      meta("Total price", info.total_price === null || info.total_price === undefined ? null : formatMoney(info.total_price)),
      meta("Seats booked", seatsBooked),
      meta("Event ID", info.event_id)),
    actions.childElementCount ? actions : null
  );

  // Seat summary + per-seat list when the venue supports seat booking
  const seatsSection = $("#event-seats-section");
  if (hasSeatBooking) {
    seatsSection.hidden = false;
    $("#seats-summary").replaceChildren(
      h("p", { class: "muted" }, `${seatsBooked} seat${seatsBooked === 1 ? "" : "s"} reserved for this event.`),
      h("p", {}, h("a", { href: `event-seats.html?booking_id=${bookingId}` }, "Open full seat map →")));
    const bySection = seatBookings.reduce((acc, sb) => {
      const section = sb.seat_section || "unknown";
      (acc[section] = acc[section] || []).push(sb);
      return acc;
    }, {});
    $("#seats-list").replaceChildren(...Object.entries(bySection).map(([section, seats]) =>
      h("div", { class: "card pad" },
        h("h3", {}, `${section.charAt(0).toUpperCase() + section.slice(1)} section (${seats.length} seats)`),
        h("div", { class: "list" }, ...seats.map(detailSeatItem)))));
  } else {
    seatsSection.hidden = true;
  }
}

function detailSeatItem(sb) {
  const sectionName = sb.seat_section ? sb.seat_section.charAt(0).toUpperCase() + sb.seat_section.slice(1) : "Unknown";
  return h("article", { class: "item" },
    h("div", { class: "item-head" },
      h("div", {}, h("h3", {}, `Seat ${sb.seat_number}`), h("p", { class: "muted" }, `Booked by: ${sb.booked_by || sb.username || "Unknown"}`)),
      h("span", { class: `badge status-${sb.status}` }, sb.status)),
    h("dl", { class: "meta compact" },
      h("div", {}, h("dt", {}, "Section"), h("dd", {}, sectionName)),
      h("div", {}, h("dt", {}, "Seat price"), h("dd", {}, sb.seat_price ? formatMoney(sb.seat_price) : "—")),
      h("div", {}, h("dt", {}, "Booked at"), h("dd", {}, formatDateTime(sb.booked_at))),
      h("div", {}, h("dt", {}, "Expires at"), h("dd", {}, sb.expires_at ? formatDateTime(sb.expires_at) : "—"))
    )
  );
}
