"use strict";

class ApiError extends Error {
  constructor(message, status, payload) {
    super(message);
    this.status = status;
    this.payload = payload;
  }
}

// FastAPI errors are { detail: "text" } or, for 422, { detail: [{ loc, msg, type }] }.
function extractMessage(payload, status) {
  if (payload && typeof payload === "object" && "detail" in payload) {
    const d = payload.detail;
    if (typeof d === "string") return d;
    if (Array.isArray(d)) {
      return d.map(e => {
        const field = Array.isArray(e.loc) ? e.loc.filter(p => p !== "body").join(".") : "";
        return field ? `${field}: ${e.msg}` : e.msg;
      }).join("; ");
    }
  }
  if (typeof payload === "string" && payload.trim() && payload.length < 200) return payload;
  if (status === 404) return "Resource not found. Please check your request and try again.";
  if (status === 500) return "Server error. Please try again later.";
  return `Request failed (HTTP ${status}).`;
}

function goToLogin() {
  const here = location.pathname.split("/").pop() + location.search;
  location.href = "login.html?next=" + encodeURIComponent(here);
}

async function request(path, { method = "GET", query, body, auth = true } = {}) {
  const base = window.APP_CONFIG.API_BASE_URL.replace(/\/+$/, "");
  const url = new URL(base + path);
  if (query) {
    for (const [k, v] of Object.entries(query)) {
      if (v !== null && v !== undefined && v !== "") url.searchParams.set(k, v);
    }
  }

  const options = { method, credentials: "include", headers: { Accept: "application/json" } };
  if (body !== undefined) {
    options.headers["Content-Type"] = "application/json";
    options.body = JSON.stringify(body);
  }

  let response;
  try {
    response = await fetch(url, options);
  } catch (_) {
    throw new ApiError(
      `Cannot reach the server at ${base}. Check that the backend is running and that its CORS settings allow this page (with credentials).`,
      0, null);
  }

  let data = null;
  const text = await response.text();
  if (text) {
    try { data = JSON.parse(text); } catch (_) { data = text; }
  }

  if (!response.ok) {
    if (response.status === 401 && auth) goToLogin();
    throw new ApiError(extractMessage(data, response.status), response.status, data);
  }
  return data;
}

// One function per documented endpoint. Paths, methods and field names come from the backend routes.
const Api = {
  health: () => request("/health", { auth: false }),
  protectedCheck: () => request("/protected"),

  signin: (email, username, password) =>
    request("/signin", { method: "POST", auth: false, body: { email, username, hash_password: password } }),
  login: (email, password) =>
    request("/login", { method: "POST", auth: false, body: { email, hash_password: password } }),
  logout: () => request("/logout", { method: "POST", auth: false }),

  exploreVenues: params => request("/explore_venues", { query: params }),
  searchVenues: params => request("/search_venues", { query: params }),
  getVenue: id => request(`/venue/${encodeURIComponent(id)}`),

  bookVenue: payload => request("/book_venue", { method: "POST", body: payload }),
  myBookings: () => request("/my_bookings"),
  cancelBooking: id => request(`/cancel_booking/${encodeURIComponent(id)}`, { method: "PUT" }),

  exploreEvents: () => request("/explore_events"),
  exploreUpcomingEvents: () => request("/explore_events/upcoming"),
  explorePastEvents: () => request("/explore_events/past"),

  viewMyVenues: () => request("/view_your_venues"),
  addVenue: payload => request("/add_venues", { method: "POST", body: payload }),
  updateVenue: (id, payload) => request(`/update_your_venues/${encodeURIComponent(id)}`, { method: "PUT", body: payload }),
  venueBookings: id => request(`/venue_bookings/${encodeURIComponent(id)}`),
  getVenue: id => request(`/venue/${encodeURIComponent(id)}`),

  // Seat booking endpoints
  bookSeat: payload => request("/book_seat", { method: "POST", body: payload }),
  mySeatBookings: () => request("/my_seat_bookings"),
  eventSeats: id => request(`/event_seats/${encodeURIComponent(id)}`),
  cancelSeatBooking: id => request(`/cancel_seat_booking/${encodeURIComponent(id)}`, { method: "PUT" }),
  replaceSeat: (participant_id, payload) => request(`/replace_seat/${encodeURIComponent(participant_id)}`, { method: "PUT", body: payload }),

  // Event/Booking endpoints
  updateEvent: (id, payload) => request(`/update_event/${encodeURIComponent(id)}`, { method: "PUT", body: payload }),
  cancelEvent: id => request(`/cancel_booking/${encodeURIComponent(id)}`, { method: "PUT" })
};
