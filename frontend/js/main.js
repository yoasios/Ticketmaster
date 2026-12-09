"use strict";

// Each page sets <body data-page="..."> and this file starts the matching initializer.
const PAGE_INITS = {
  home: "initHomePage",
  venue: "initVenuePage",
  "venue-detail": "initVenueDetailPage",
  login: "initLoginPage",
  register: "initRegisterPage",
  bookings: "initMyBookingsPage",
  "update-event": "initUpdateEventPage",
  venues: "initMyVenuesPage",
  events: "initEventsPage",
  "seat-bookings": "initMySeatBookingsPage",
  "event-seats": "initEventSeatsPage",
  "book-seats": "initBookSeatsPage",
  "event-detail": "initEventDetailPage"
};

document.addEventListener("DOMContentLoaded", () => {
  const name = PAGE_INITS[document.body.dataset.page];
  if (name && typeof window[name] === "function") window[name]();
});
