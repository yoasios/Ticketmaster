"use strict";

/* ---------- Event seats page ---------- */

async function initEventSeatsPage() {
  renderNav("bookings");
  if (!(await Auth.requireLogin())) return;
  const bookingId = new URLSearchParams(location.search).get("booking_id");
  if (!bookingId) {
    notify($("#page-alert"), "error", "No booking ID provided.");
    return;
  }
  loadEventSeats(bookingId);
}

async function loadEventSeats(bookingId) {
  const infoSection = $("#event-info");
  const seatsGrid = $("#seats-grid");
  const box = $("#page-alert");

  infoSection.replaceChildren(h("p", { class: "muted" }, "Loading event information…"));
  seatsGrid.replaceChildren();

  try {
    const data = await Api.eventSeats(bookingId);
    const seatBookings = Array.isArray(data && data.seat_bookings) ? [...data.seat_bookings] : [];

    // Display event info
    const eventInfo = data.event_info || {};
    infoSection.replaceChildren(
      h("h2", {}, eventInfo.event_name || "Unknown event"),
      h("p", { class: "muted" }, `${eventInfo.venue_name || "Unknown venue"} · ${formatDate(eventInfo.date)} at ${formatTime(eventInfo.entry_time)}`),
      h("dl", { class: "meta" },
        h("div", {}, h("dt", {}, "Venue"), h("dd", {}, eventInfo.venue_name || "—")),
        h("div", {}, h("dt", {}, "Date"), h("dd", {}, formatDate(eventInfo.date))),
        h("div", {}, h("dt", {}, "Entry time"), h("dd", {}, formatTime(eventInfo.entry_time))),
        h("div", {}, h("dt", {}, "Duration"), h("dd", {}, eventInfo.duration_hours ? `${eventInfo.duration_hours} h` : "—")),
        h("div", {}, h("dt", {}, "Total seats booked"), h("dd", {}, seatBookings.length))
      )
    );

    if (!seatBookings.length) {
      seatsGrid.replaceChildren(h("div", { class: "empty" },
        h("h3", {}, "No seats booked yet"),
        h("p", { class: "muted" }, "This event doesn't have any seat reservations yet.")));
      return;
    }

    // Group seats by section
    const bySection = seatBookings.reduce((acc, sb) => {
      const section = sb.seat_section || "unknown";
      if (!acc[section]) acc[section] = [];
      acc[section].push(sb);
      return acc;
    }, {});

    // Display seats grouped by section
    seatsGrid.replaceChildren(...Object.entries(bySection).map(([section, seats]) =>
      h("div", { class: "card pad" },
        h("h3", {}, `${section.charAt(0).toUpperCase() + section.slice(1)} section (${seats.length} seats)`),
        h("div", { class: "list" }, ...seats.map(seatCardItem)))
    ));
  } catch (err) {
    infoSection.replaceChildren();
    seatsGrid.replaceChildren();
    notify(box, "error", err.message);
  }
}

function seatCardItem(sb) {
  const sectionName = sb.seat_section ? sb.seat_section.charAt(0).toUpperCase() + sb.seat_section.slice(1) : "Unknown";
  return h("article", { class: "item" },
    h("div", { class: "item-head" },
      h("div", {}, h("h3", {}, `Seat ${sb.seat_number}`), h("p", { class: "muted" }, `Booked by: ${sb.username || "Unknown"}`)),
      h("span", { class: `badge status-${sb.status}` }, sb.status)),
    h("dl", { class: "meta" },
      h("div", {}, h("dt", {}, "Section"), h("dd", {}, sectionName)),
      h("div", {}, h("dt", {}, "Seat price"), h("dd", {}, sb.seat_price ? formatMoney(sb.seat_price) : "—")),
      h("div", {}, h("dt", {}, "Booked at"), h("dd", {}, formatDateTime(sb.booked_at))),
      h("div", {}, h("dt", {}, "Expires at"), h("dd", {}, sb.expires_at ? formatDateTime(sb.expires_at) : "—"))
    )
  );
}

/* ---------- Book seats page ---------- */

async function initBookSeatsPage() {
  renderNav("bookings");
  if (!(await Auth.requireLogin())) return;
  const bookingId = new URLSearchParams(location.search).get("booking_id");
  if (!bookingId) {
    notify($("#page-alert"), "error", "No booking ID provided.");
    return;
  }
  loadBookSeatsForm(bookingId);
}

async function loadBookSeatsForm(bookingId) {
  const infoSection = $("#event-info");
  const box = $("#booking-alert");
  const btn = $("#book-btn");
  const seatMap = $("#seat-map");
  const selectedSeatInfo = $("#selected-seat-info");
  const existingSection = $("#existing-seats");
  const seatsList = $("#seats-list");

  infoSection.replaceChildren(h("p", { class: "muted" }, "Loading event information…"));

  let selectedSeat = null;
  let currentSection = "front";
  const replaceParticipantId = new URLSearchParams(location.search).get("replace");
  const isReplaceMode = replaceParticipantId !== null;

  try {
    const data = await Api.eventSeats(bookingId);
    const seatBookings = Array.isArray(data && data.seat_bookings) ? [...data.seat_bookings] : [];
    const eventInfo = data.event_info || {};

    // Check if venue has seat capacity
    if (!eventInfo.venue_max_capacity || eventInfo.venue_max_capacity < 55) {
      notify($("#page-alert"), "error", "This venue does not support seat booking (capacity < 55).");
      return;
    }

    // Display event info
    infoSection.replaceChildren(
      h("h2", {}, eventInfo.event_name || "Unknown event"),
      h("p", { class: "muted" }, `${eventInfo.venue_name || "Unknown venue"} · ${formatDate(eventInfo.date)} at ${formatTime(eventInfo.entry_time)}`),
      h("dl", { class: "meta" },
        h("div", {}, h("dt", {}, "Venue"), h("dd", {}, eventInfo.venue_name || "—")),
        h("div", {}, h("dt", {}, "Date"), h("dd", {}, formatDate(eventInfo.date))),
        h("div", {}, h("dt", {}, "Entry time"), h("dd", {}, formatTime(eventInfo.entry_time))),
        h("div", {}, h("dt", {}, "Duration"), h("dd", {}, eventInfo.duration_hours ? `${eventInfo.duration_hours} h` : "—"))
      )
    );

    // Update button text for replace mode
    if (isReplaceMode) {
      btn.textContent = "Replace seat";
      const bookTitle = $("#book-title");
      if (bookTitle) bookTitle.textContent = "Replace your seat";
    }

    // Display existing seat bookings
    if (seatBookings.length > 0) {
      existingSection.hidden = false;
      seatsList.replaceChildren(...seatBookings.map(sb => {
        const sectionName = sb.seat_section ? sb.seat_section.charAt(0).toUpperCase() + sb.seat_section.slice(1) : "Unknown";
        return h("div", { class: "item" },
          h("div", { class: "item-head" },
            h("div", {}, h("h3", {}, `Seat ${sb.seat_number} (${sectionName})`), h("p", { class: "muted" }, formatDateTime(sb.booked_at))),
            h("span", { class: `badge status-${sb.status}` }, sb.status))
        );
      }));
    }

    // Create a set of booked seats for quick lookup
    const bookedSeats = new Set();
    seatBookings.forEach(sb => {
      if (sb.status === "booked") {
        bookedSeats.add(`${sb.seat_section}-${sb.seat_number}`);
      }
    });

    // Render seat map function
    const renderSeatMap = (section) => {
      currentSection = section;
      const sectionSeats = eventInfo[`${section}_seats`] || 0;
      const sectionPrice = eventInfo[`${section}_seat_price`] !== undefined && eventInfo[`${section}_seat_price`] !== null ? eventInfo[`${section}_seat_price`] : 0;

      if (sectionSeats === 0) {
        seatMap.replaceChildren(h("p", { class: "muted" }, `No ${section} seats configured for this venue.`));
        return;
      }

      // Create legend
      const legend = h("div", { class: "seat-legend" },
        h("div", { class: "seat-legend-item" },
          h("div", { class: "seat-legend-sample available" }),
          h("span", {}, "Available")),
        h("div", { class: "seat-legend-item" },
          h("div", { class: "seat-legend-sample booked" }),
          h("span", {}, "Booked"))
      );

      // Create seat grid
      const seats = [];
      for (let i = 1; i <= sectionSeats; i++) {
        const seatKey = `${section}-${i}`;
        const isBooked = bookedSeats.has(seatKey);
        const isSelected = selectedSeat && selectedSeat.section === section && selectedSeat.number === i;

        const seatEl = h("div", {
          class: `seat ${isBooked ? "booked" : "available"} ${isSelected ? "selected" : ""}`,
          "data-section": section,
          "data-number": i
        }, String(i));

        if (!isBooked) {
          seatEl.addEventListener("click", () => {
            // Deselect previous selection
            document.querySelectorAll(".seat.selected").forEach(s => s.classList.remove("selected"));

            // Select this seat
            seatEl.classList.add("selected");
            selectedSeat = { section, number: i, price: sectionPrice };
            selectedSeatInfo.textContent = `Selected: Seat ${i} (${section}) - ${formatMoney(sectionPrice)}`;
            btn.disabled = false;
          });
        }

        seats.push(seatEl);
      }

      seatMap.replaceChildren(legend, ...seats);
    };

    // Initial render for front section
    renderSeatMap("front");

    // Tab switching
    document.querySelectorAll("#section-tabs .tab").forEach(tab => {
      tab.addEventListener("click", () => {
        document.querySelectorAll("#section-tabs .tab").forEach(t => {
          t.classList.remove("active");
          t.setAttribute("aria-selected", "false");
        });
        tab.classList.add("active");
        tab.setAttribute("aria-selected", "true");

        const section = tab.dataset.section;
        renderSeatMap(section);
        selectedSeat = null;
        selectedSeatInfo.textContent = "";
        btn.disabled = true;
      });
    });

    // Handle book button click
    btn.addEventListener("click", async () => {
      if (!selectedSeat) return;

      box.replaceChildren();
      setBusy(btn, true, isReplaceMode ? "Replacing seat…" : "Booking seat…");
      try {
        let res;
        if (isReplaceMode) {
          const payload = {
            seat_section: selectedSeat.section,
            seat_number: selectedSeat.number
          };
          res = await Api.replaceSeat(replaceParticipantId, payload);
          box.replaceChildren(h("div", { class: "alert success" },
            h("strong", {}, res.message || "Seat replaced."),
            h("div", {}, `Old seat: ${res.old_seat}`),
            h("div", {}, `New seat: ${res.new_seat}`),
            h("div", {}, `Price: ${formatMoney(res.seat_price)}`),
            h("a", { href: `my-seat-bookings.html` }, "View my seat bookings")));
        } else {
          const payload = {
            book_id: Number(bookingId),
            seat_number: selectedSeat.number,
            seat_section: selectedSeat.section
          };
          res = await Api.bookSeat(payload);
          box.replaceChildren(h("div", { class: "alert success" },
            h("strong", {}, res.message || "Seat booked."),
            h("div", {}, `Seat #${selectedSeat.number} in ${selectedSeat.section} section`),
            h("div", {}, `Price: ${formatMoney(res.seat_price)}`),
            h("a", { href: `event-seats.html?booking_id=${bookingId}` }, "View all seats")));
        }
        btn.disabled = true;
      } catch (err) {
        notify(box, "error", err.message);
        setBusy(btn, false);
      }
    });
  } catch (err) {
    infoSection.replaceChildren();
    notify($("#page-alert"), "error", err.message);
  }
}

/* ---------- My seat bookings ---------- */

async function initMySeatBookingsPage() {
  renderNav("seat-bookings");
  if (!(await Auth.requireLogin())) return;
  loadSeatBookings();
}

async function loadSeatBookings() {
  const list = $("#seat-booking-list");
  const box = $("#page-alert");
  list.replaceChildren(h("p", { class: "muted" }, "Loading your seat bookings…"));

  try {
    const data = await Api.mySeatBookings();
    const seatBookings = Array.isArray(data && data.seat_bookings) ? [...data.seat_bookings] : [];
    seatBookings.sort((a, b) => new Date(b.booked_at) - new Date(a.booked_at));

    if (!seatBookings.length) {
      list.replaceChildren(h("div", { class: "empty" },
        h("h3", {}, "No seat bookings yet"),
        h("p", { class: "muted" }, "Book a venue with seat capacity (55+) to reserve specific seats."),
        h("a", { class: "btn btn-primary", href: "index.html" }, "Browse venues")));
      return;
    }
    list.replaceChildren(...seatBookings.map(seatBookingItem));
  } catch (err) {
    list.replaceChildren();
    notify(box, "error", err.message);
  }
}

function seatBookingItem(sb) {
  const meta = (label, value) => h("div", {}, h("dt", {}, label), h("dd", {}, value === null || value === undefined || value === "" ? "—" : String(value)));
  const actions = h("div", { class: "row-actions" });

  if (sb.status === "booked") {
    // Replace seat button
    const replace = h("a", { class: "btn btn-outline btn-sm", href: `book-seats.html?booking_id=${sb.book_id}&replace=${sb.participant_id}` }, "Replace seat");
    actions.append(replace);

    // Cancel seat button
    const cancel = h("button", { class: "btn btn-danger btn-sm", type: "button" }, "Cancel seat");
    cancel.addEventListener("click", async () => {
      if (!window.confirm(`Cancel seat booking #${sb.participant_id}?`)) return;
      setBusy(cancel, true, "Cancelling…");
      try {
        const res = await Api.cancelSeatBooking(sb.participant_id);
        await loadSeatBookings();
        notify($("#page-alert"), "success", (res && res.message) || "Seat booking cancelled.");
      } catch (err) {
        notify($("#page-alert"), "error", err.message);
        setBusy(cancel, false);
      }
    });
    actions.append(cancel);
  }

  const sectionName = sb.seat_section ? sb.seat_section.charAt(0).toUpperCase() + sb.seat_section.slice(1) : "Unknown";

  return h("article", { class: "card item" },
    h("div", { class: "item-head" },
      h("div", {}, h("h3", {}, `Seat ${sb.seat_number} (${sectionName})`), h("p", { class: "muted" }, `${sb.venue_name || "Unknown venue"} · ${sb.event_name || "Unknown event"}`)),
      h("span", { class: `badge status-${sb.status}` }, sb.status)),
    h("dl", { class: "meta" },
      meta("Event date", formatDate(sb.event_date)),
      meta("Entry time", formatTime(sb.entry_time)),
      meta("Section", sectionName),
      meta("Seat number", sb.seat_number),
      meta("Seat price", sb.seat_price === null || sb.seat_price === undefined ? null : formatMoney(sb.seat_price)),
      meta("Booked at", formatDateTime(sb.booked_at)),
      meta("Expires at", sb.expires_at ? formatDateTime(sb.expires_at) : null),
      meta("Booking ID", sb.book_id),
      meta("Participant ID", sb.participant_id)),
    actions);
}
