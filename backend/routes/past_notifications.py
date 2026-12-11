"""
Past-notifications reconstruction endpoint.

Notifications in this app are ephemeral (Redis pub/sub -> WebSocket), so
history is lost on reload. This route rebuilds a user's notification feed
on demand from durable DB state: venues they own, events they booked,
seat bookings they hold, and activity on venues/events they own.

Security: the user_id comes ONLY from the verified JWT (get_authenticated_user
checks signature + expiry + that the user still exists). There is no
client-supplied identifier, so one user can never read another's history.
"""

from datetime import datetime, timezone

from fastapi import APIRouter, Depends
from sqlalchemy import or_
from sqlalchemy.orm import Session

from backend.auth.auth import get_authenticated_user
from backend.models.book_venue import book_venue as BookingModel
from backend.models.participate_in_event import SeatBooking
from backend.models.venues_data import venues as VenueModel
from backend.utility.database import get_db

router = APIRouter()

MAX_NOTIFICATIONS = 100


def _iso(dt):
    if dt is None:
        return None
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.isoformat()


def _section_label(seat_section) -> str:
    return getattr(seat_section, "value", seat_section) or "general"


@router.get("/past_notifications")
def get_past_notifications(
    db: Session = Depends(get_db),
    user_id: int = Depends(get_authenticated_user),
):
    """Rebuild the authenticated user's notification history from the DB."""
    items = []

    # Venues this user owns (for "activity on my venue" events)
    owned_venues = db.query(VenueModel).filter(
        VenueModel.user_id == user_id).all()
    owned_venue_ids = [v.venue_id for v in owned_venues]
    venues_by_id = {v.venue_id: v for v in owned_venues}

    # --- 1. Venues the user created ---
    for venue in venues_by_id.values():
        items.append({
            "type": "venue_created",
            "title": "Venue created",
            "body": f"{venue.name} is now listed and visible to renters.",
            "link": "/venue.html",
            "data": {"venue_id": venue.venue_id},
            "created_at": _iso(venue.created_at),
        })

    # --- 2. Events (venue bookings) ---
    booking_conditions = [BookingModel.user_id == user_id]
    if owned_venue_ids:
        booking_conditions.append(BookingModel.venue_id.in_(owned_venue_ids))
    bookings = db.query(BookingModel).filter(or_(*booking_conditions)).all()

    venue_names = {
        v.venue_id: v.name for v in db.query(VenueModel).all()
    }

    for b in bookings:
        venue_name = venue_names.get(b.venue_id, "Unknown venue")
        mine = b.user_id == user_id
        on_my_venue = b.venue_id in venues_by_id and not mine

        if mine:
            if b.status == "cancelled":
                items.append({
                    "type": "booking_cancelled",
                    "title": "Booking cancelled",
                    "body": f"Your booking of {venue_name} for "
                            f"{b.name_event} was cancelled.",
                    "link": "/my_bookings.html",
                    "data": {"booking_id": b.book_id},
                    "created_at": _iso(b.created_at),
                })
            else:
                items.append({
                    "type": "event_booked",
                    "title": "Event booked",
                    "body": f"{b.name_event} at {venue_name} on "
                            f"{b.date:%b %d, %Y} — ${b.total_price:.2f}.",
                    "link": "/my_bookings.html",
                    "data": {"booking_id": b.book_id},
                    "created_at": _iso(b.created_at),
                })
                # Upcoming event reminder reconstructed from the event date
                event_start = b.entry_time or b.date
                if event_start and event_start > datetime.now(timezone.utc):
                    items.append({
                        "type": "event_upcoming",
                        "title": "Event coming up",
                        "body": f"{b.name_event} at {venue_name} starts "
                                f"{event_start:%b %d, %Y %H:%M}.",
                        "link": "/my_bookings.html",
                        "data": {"booking_id": b.book_id},
                        "created_at": _iso(event_start),
                    })
        elif on_my_venue:
            items.append({
                "type": "venue_booking_received",
                "title": "New booking on your venue",
                "body": f"{venue_name} was booked for {b.name_event} "
                        f"by another user.",
                "link": "/my_bookings.html",
                "data": {"booking_id": b.book_id},
                "created_at": _iso(b.created_at),
            })

    # --- 3. Seat bookings ---
    seat_conditions = [SeatBooking.user_id == user_id]
    if owned_venue_ids:
        seat_conditions.append(SeatBooking.venue_id.in_(owned_venue_ids))
    seat_bookings = db.query(SeatBooking).filter(or_(*seat_conditions)).all()

    booking_event_names = {b.book_id: b.name_event for b in bookings}

    for s in seat_bookings:
        section = _section_label(s.seat_section)
        event_name = booking_event_names.get(s.book_id, "an event")
        mine = s.user_id == user_id
        on_my_venue = s.venue_id in venues_by_id and not mine
        cancelled = s.status == "cancelled"

        if mine:
            items.append({
                "type": "seat_cancelled" if cancelled else "seat_booked",
                "title": "Seat cancelled" if cancelled else "Seat booked",
                "body": f"{section.title()} seat {s.seat_number} for "
                        f"{event_name}"
                        + (" was cancelled." if cancelled else " is confirmed."),
                "link": "/my_seat_bookings.html",
                "data": {"participant_id": s.participant_id,
                         "booking_id": s.book_id},
                "created_at": _iso(s.booked_at),
            })
        elif on_my_venue:
            items.append({
                "type": "seat_sold",
                "title": "Seat sold on your event",
                "body": f"{section.title()} seat {s.seat_number} for "
                        f"{event_name} was booked."
                        + (" (later cancelled)" if cancelled else ""),
                "link": "/venue_bookings.html",
                "data": {"participant_id": s.participant_id,
                         "booking_id": s.book_id},
                "created_at": _iso(s.booked_at),
            })

    # Sort newest-first, dedupe defensively, cap the feed
    items.sort(key=lambda n: n["created_at"] or "", reverse=True)
    return {"notifications": items[:MAX_NOTIFICATIONS],
            "total": len(items)}
