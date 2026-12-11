from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from sqlalchemy import and_
from backend.utility.database import get_db
from backend.models.participate_in_event import SeatBooking
from backend.models.book_venue import book_venue as BookingModel
from backend.models.venues_data import venue_has_seat_sections, venues as VenuesModel
from backend.models.user_data import User
from backend.auth.auth import get_authenticated_user
from backend.redis.redis_client import cache
from backend.security.rate_limiter import rate_limit, get_client_ip
from backend.notifications import notify_user
from datetime import datetime, timezone, timedelta
import logging

logger = logging.getLogger(__name__)

router = APIRouter()


@router.put("/replace_seat/{participant_id}")
@rate_limit(get_client_ip, max_requests=30, window_seconds=60)
def replace_seat(
    participant_id: int,
    seat_data: dict,
    request: Request,
    db: Session = Depends(get_db),
    user_id: int = Depends(get_authenticated_user)
):
    """
    Replace a seat booking with a different seat (atomic operation)
    Cancels old seat and books new seat in a single transaction
    """
    # Verify user owns the current seat booking WITH ROW LOCK
    # Use with_for_update to lock the row for the duration of the transaction
    current_seat = db.query(SeatBooking).filter(
        SeatBooking.participant_id == participant_id,
        SeatBooking.user_id == user_id
    ).with_for_update().first()

    if not current_seat:
        raise HTTPException(status_code=404, detail="Seat booking not found")

    if current_seat.status != "booked":
        raise HTTPException(
            status_code=400,
            detail=f"Cannot replace seat with status '{current_seat.status}'"
        )

    # Get booking and venue details
    booking = db.query(BookingModel).filter(BookingModel.book_id == current_seat.book_id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")

    venue = db.query(VenuesModel).filter(VenuesModel.venue_id == booking.venue_id).first()
    if not venue:
        raise HTTPException(status_code=404, detail="Venue not found")

    # Resolve seat section capacity:
    # - Sectioned venues (55+): front/middle/back sections.
    # - Normal venues (<55): single 'general' section, requires booking.seat_price.
    has_sections = venue_has_seat_sections(venue)

    # Validate new seat data
    new_section = seat_data.get("seat_section")
    new_number = seat_data.get("seat_number")

    if not new_section or new_section not in ["front", "middle", "back", "general"]:
        raise HTTPException(status_code=400, detail="Invalid seat section")

    if not new_number or new_number < 1:
        raise HTTPException(status_code=400, detail="Invalid seat number")

    section_capacity = None
    if has_sections:
        if new_section == "front":
            section_capacity = venue.front_seats
        elif new_section == "middle":
            section_capacity = venue.middle_seats
        elif new_section == "back":
            section_capacity = venue.back_seats
        # "general" -> None -> rejected below
    else:
        if new_section != "general":
            raise HTTPException(
                status_code=400,
                detail="This venue has no seat sections; use the 'general' section"
            )
        if booking.seat_price is None:
            raise HTTPException(
                status_code=400,
                detail="This event does not offer seat booking (no seat price was set when the venue was booked)"
            )
        section_capacity = venue.max_capacity

    if section_capacity is None:
        raise HTTPException(
            status_code=400,
            detail=f"Venue does not have {new_section} seat section configured"
        )

    if new_number > section_capacity:
        raise HTTPException(
            status_code=400,
            detail=f"Seat number {new_number} exceeds {new_section} section capacity ({section_capacity} seats)"
        )

    # Check if new seat slot is occupied - a cancelled row still occupies the
    # unique (book_id, seat_number, seat_section) slot and must be reactivated.
    target_row = db.query(SeatBooking).filter(
        and_(
            SeatBooking.book_id == current_seat.book_id,
            SeatBooking.seat_number == new_number,
            SeatBooking.seat_section == new_section
        )
    ).with_for_update().first()

    if target_row and target_row.status == "booked":
        raise HTTPException(
            status_code=409,
            detail=f"Seat {new_number} in {new_section} section is already booked for this event"
        )

    # Calculate event end time for Redis lock
    if booking.date.tzinfo is None:
        event_end_time = booking.date.replace(tzinfo=timezone.utc) + timedelta(hours=booking.how_long)
    else:
        event_end_time = booking.date + timedelta(hours=booking.how_long)

    # Atomic transaction: lock new seat FIRST, then unlock old seat
    # This prevents the race condition where old seat is unlocked but new seat lock fails
    try:
        # Step 1: Lock new seat in Redis (do this BEFORE unlocking old seat)
        seat_locked = cache.lock_seat(
            book_id=current_seat.book_id,
            seat_number=new_number,
            seat_section=new_section,
            user_id=user_id,
            expires_at=event_end_time
        )

        if not seat_locked:
            # Stale-lock recovery: DB shows the target seat is free, so an old
            # lock is orphaned. Clear it and retry once.
            if cache.is_seat_lock_stale(current_seat.book_id, new_number, new_section):
                logger.warning(
                    f"Clearing stale seat lock: {new_section} {new_number} "
                    f"in booking {current_seat.book_id}"
                )
                cache.force_unlock_seat(current_seat.book_id, new_number, new_section)
                seat_locked = cache.lock_seat(
                    book_id=current_seat.book_id,
                    seat_number=new_number,
                    seat_section=new_section,
                    user_id=user_id,
                    expires_at=event_end_time
                )

        if not seat_locked:
            raise HTTPException(
                status_code=409,
                detail=f"Seat {new_number} in {new_section} section is currently being booked by another user. Please try again."
            )

        # Step 2: Mark old seat as cancelled in database
        current_seat.status = "cancelled"
        current_seat.cancelled_at = datetime.now(timezone.utc)

        # Step 3: Unlock old seat in Redis (now that new seat is locked)
        cache.unlock_seat(
            current_seat.book_id, 
            current_seat.seat_number, 
            current_seat.seat_section,
            user_id=user_id  # Verify ownership during unlock
        )

        # Determine seat price
        seat_price = seat_data.get("seat_price")
        if seat_price is None:
            if new_section == "front" and booking.front_seat_price:
                seat_price = booking.front_seat_price
            elif new_section == "middle" and booking.middle_seat_price:
                seat_price = booking.middle_seat_price
            elif new_section == "back" and booking.back_seat_price:
                seat_price = booking.back_seat_price
            elif new_section == "general" and booking.seat_price:
                seat_price = booking.seat_price
            else:
                seat_price = 0.0

        # Create or reactivate the new seat booking
        if target_row is not None:
            target_row.user_id = user_id
            target_row.venue_id = booking.venue_id
            target_row.seat_price = seat_price
            target_row.status = "booked"
            target_row.booked_at = datetime.now(timezone.utc)
            target_row.expires_at = event_end_time
            new_seat = target_row
        else:
            new_seat = SeatBooking(
                book_id=current_seat.book_id,
                user_id=user_id,
                venue_id=booking.venue_id,
                seat_number=new_number,
                seat_section=new_section,
                seat_price=seat_price,
                status="booked",
                expires_at=event_end_time
            )
            db.add(new_seat)

        db.commit()

        old_section = getattr(current_seat.seat_section, "value", current_seat.seat_section)
        logger.info(
            f"Seat replaced: Old seat {current_seat.seat_number} ({old_section}) -> "
            f"New seat {new_number} ({new_section}) for Booking {current_seat.book_id} by User {user_id}"
        )

        actor = db.query(User).filter(User.id == user_id).first()
        actor_name = actor.username if actor else "A user"
        replace_msg = (
            f"Seat changed from {current_seat.seat_number} ({old_section}) "
            f"to {new_number} ({new_section}) for \"{booking.name_event or 'Untitled event'}\""
        )
        notify_user(
            user_id, "seat_replaced", "Seat replaced", replace_msg,
            link=f"event-seats.html?booking_id={current_seat.book_id}",
            data={"booking_id": current_seat.book_id}
        )
        if booking.user_id and booking.user_id != user_id:
            notify_user(
                booking.user_id, "seat_replaced", f"{actor_name} changed seats at your event",
                replace_msg,
                link=f"event-detail.html?booking_id={current_seat.book_id}",
                data={"booking_id": current_seat.book_id}
            )

        return {
            "message": "Seat replaced successfully",
            "old_participant_id": current_seat.participant_id,
            "new_participant_id": new_seat.participant_id,
            "old_seat": f"{current_seat.seat_number} ({old_section})",
            "new_seat": f"{new_number} ({new_section})",
            "seat_price": seat_price
        }

    except HTTPException:
        db.rollback()
        # Re-lock old seat if transaction failed (undo the unlock we did)
        cache.lock_seat(
            book_id=current_seat.book_id,
            seat_number=current_seat.seat_number,
            seat_section=current_seat.seat_section,
            user_id=user_id,
            expires_at=event_end_time
        )
        # Unlock new seat since we won't be using it
        cache.unlock_seat(
            current_seat.book_id,
            new_number,
            new_section,
            user_id=user_id
        )
        raise
    except Exception as e:
        db.rollback()
        logger.error(f"Failed to replace seat: {str(e)}")
        # Attempt to restore original state
        cache.lock_seat(
            book_id=current_seat.book_id,
            seat_number=current_seat.seat_number,
            seat_section=current_seat.seat_section,
            user_id=user_id,
            expires_at=event_end_time
        )
        cache.unlock_seat(
            current_seat.book_id,
            new_number,
            new_section,
            user_id=user_id
        )
        raise HTTPException(status_code=500, detail=f"Failed to replace seat: {str(e)}")
