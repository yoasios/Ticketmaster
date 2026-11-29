"use strict";

// Each page sets <body data-page="..."> and this file starts the matching initializer.
const PAGE_INITS = {
  home: "initHomePage",
  venue: "initVenuePage",
  login: "initLoginPage",
  register: "initRegisterPage",
  bookings: "initMyBookingsPage",
  venues: "initMyVenuesPage"
};

document.addEventListener("DOMContentLoaded", () => {
  const name = PAGE_INITS[document.body.dataset.page];
  if (name && typeof window[name] === "function") window[name]();
});
