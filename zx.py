"""
Seed script: creates demo data for local development/playground use.

Creates:
  * user "zx" (zx@gmail.com / zx123456) - owns 5 venues
  * user "zx_booker" (zxbooker@test.local / zx123456) - aged account that
    books all 5 venues and takes 1 seat on each event (5 seat bookings)

Venue mix:
  * 3 small venues (<55 capacity) -> 'general' seat section
  * 2 large venues (55+ capacity) -> front/middle/back seat breakdown

Run from the repo root:
    venv\\Scripts\\python.exe zx.py

NOTE: this seeds whatever database `datapass` in .env points to.
"""

import random
import sys
from datetime import datetime, timedelta, timezone

from backend.utility.database import Base, engine, SessionLocal, ensure_columns
from backend.models.user_data import User
from backend.models.venues_data import venues as VenueModel
from backend.models.book_venue import book_venue as BookingModel
from backend.models.participate_in_event import SeatBooking
from backend.auth.hash import hash_password
from backend.notifications import notify_user
from backend.redis.redis_client import cache

PASSWORD = "zx123456"
ZX_EMAIL = "zx@gmail.com"
ZX_USERNAME = "zx"
BOOKER_EMAIL = "zxbooker@test.local"
BOOKER_USERNAME = "zx_booker"

LOCATIONS = [
    "Downtown Convention Center", "Riverside Hall", "Maple Street Arena",
    "Old Town Theater", "Harbor View Pavilion", "Unity Gardens",
    "Grand Ballroom", "Tech Hub Loft",
]
DESCRIPTIONS = [
    "Spacious venue suitable for concerts, parties and corporate events.",
    "Cozy space perfect for workshops, meetups and small gatherings.",
    "Modern hall with great acoustics and lighting for live events.",
    "Intimate venue ideal for comedy nights, dinners and private functions.",
    "Large open floor plan with stage area and premium sound system.",
]
CATEGORIES = [
    "Music & Concerts", "Comedy & Entertainment", "Knowledge & Learning",
    "Business & Networking", "Social & Cultural Events", "Others",
]
EVENT_NAMES = [
    "Neon Nights", "Startup Mixer", "Comedy Hour", "Workshop Series",
    "Charity Gala", "Open Mic Evening",
]


def rand_venue_name(i: int) -> str:
    adjectives = ["Golden", "Silver", "Crimson", "Midnight", "Solar", "Velvet"]
    nouns = ["Hall", "Arena", "Theater", "Lounge", "Studio", "Commons"]
    return f"{random.choice(adjectives)} {random.choice(nouns)} #{i}"


def get_or_create_user(db, email, username, age_days=30):
    user = db.query(User).filter(User.email == email).first()
    if user:
        return user
    user = User(
        email=email,
        username=username,
        hash_password=hash_password(PASSWORD),
        created_at=datetime.now(timezone.utc) - timedelta(days=age_days),
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def make_venue(db, owner_id: int, i: int, large: bool):
    if large:
        capacity = random.choice([60, 80, 100])
        # random split that sums to capacity
        f = random.randint(10, capacity // 3)
        m = random.randint(10, capacity // 3)
        b = capacity - f - m
        while b < 10:
            f -= 1
            b += 1
        return VenueModel(
            name=rand_venue_name(i),
            description=random.choice(DESCRIPTIONS),
            location=random.choice(LOCATIONS),
            price_per_hour=random.choice([50, 75, 100, 150, 200]),
            category=random.choice(CATEGORIES),
            status="active",
            user_id=owner_id,
            max_capacity=capacity,
            front_seats=f,
            middle_seats=m,
            back_seats=b,
        )
    capacity = random.choice([20, 30, 40, 50])
    return VenueModel(
        name=rand_venue_name(i),
        description=random.choice(DESCRIPTIONS),
        location=random.choice(LOCATIONS),
        price_per_hour=random.choice([30, 50, 75, 100]),
        category=random.choice(CATEGORIES),
        status="active",
        user_id=owner_id,
        max_capacity=capacity,
    )


def make_booking(db, booker_id: int, venue, i: int, extra_days: int = 0):
    days_out = 10 + i * 7 + extra_days  # spread bookings >=6 days apart
    entry = datetime.now(timezone.utc) + timedelta(days=days_out, hours=9)
    how_long = random.choice([2, 3, 4])

    if venue.front_seats:
        # sectioned venue -> section pricing
        fp, mp, bp = random.randint(5, 15), random.randint(5, 15), random.randint(5, 15)
        total = (fp * venue.front_seats + mp * venue.middle_seats + bp * venue.back_seats) * how_long
        seat_price = None
        f_price, m_price, b_price = fp, mp, bp
    else:
        # small venue -> flat seat price (enables 'general' seat sales)
        seat_price = float(random.randint(10, 40))
        total = venue.price_per_hour * how_long
        f_price = m_price = b_price = None

    booking = BookingModel(
        venue_id=venue.venue_id,
        user_id=booker_id,
        how_long=how_long,
        how_many_people=random.choice([None, 10, 25, 50]),
        total_price=total,
        date=entry,
        name_event=random.choice(EVENT_NAMES),
        description=random.choice(DESCRIPTIONS),
        entry_time=entry,
        status="confirmed",
        front_seat_price=f_price,
        middle_seat_price=m_price,
        back_seat_price=b_price,
        seat_price=seat_price,
    )
    db.add(booking)
    db.commit()
    db.refresh(booking)
    return booking


def make_seat(db, booker_id: int, booking, venue):
    if venue.front_seats:
        # pick a random section weighted by size
        sections = []
        for name, count, price in (
            ("front", venue.front_seats, booking.front_seat_price),
            ("middle", venue.middle_seats, booking.middle_seat_price),
            ("back", venue.back_seats, booking.back_seat_price),
        ):
            if count:
                sections.append((name, count, price))
        section, count, price = random.choice(sections)
        seat_number = random.randint(1, count)
        seat_price = float(price) if price else None
    else:
        section, seat_number = "general", random.randint(1, venue.max_capacity)
        seat_price = booking.seat_price

    seat = SeatBooking(
        book_id=booking.book_id,
        user_id=booker_id,
        venue_id=venue.venue_id,
        seat_number=seat_number,
        seat_section=section,
        seat_price=seat_price,
        status="booked",
        booked_at=datetime.now(timezone.utc),
        expires_at=booking.date + timedelta(hours=booking.how_long),
    )
    db.add(seat)
    db.commit()
    return seat


def seat_slot_options(booking, venue):
    """All valid (section, seat_number, price) slots for a booking."""
    options = []
    if venue.front_seats:
        for section, count, price in (
            ("front", venue.front_seats, booking.front_seat_price),
            ("middle", venue.middle_seats, booking.middle_seat_price),
            ("back", venue.back_seats, booking.back_seat_price),
        ):
            if count:
                for n in range(1, count + 1):
                    options.append((section, n, float(price) if price else None))
    else:
        for n in range(1, venue.max_capacity + 1):
            options.append(("general", n, booking.seat_price))
    return options


def book_seats(db, booker_id: int, booking, venue, count: int):
    """Book `count` unique seats on an event; returns list of SeatBooking."""
    taken = {
        (s.seat_section.value if hasattr(s.seat_section, "value") else s.seat_section,
         s.seat_number)
        for s in db.query(SeatBooking).filter(
            SeatBooking.book_id == booking.book_id,
            SeatBooking.status == "booked",
        ).all()
    }
    free = [o for o in seat_slot_options(booking, venue)
            if (o[0], o[1]) not in taken]
    random.shuffle(free)
    created = []
    for section, seat_number, seat_price in free[:count]:
        seat = SeatBooking(
            book_id=booking.book_id,
            user_id=booker_id,
            venue_id=venue.venue_id,
            seat_number=seat_number,
            seat_section=section,
            seat_price=seat_price,
            status="booked",
            booked_at=datetime.now(timezone.utc),
            expires_at=booking.date + timedelta(hours=booking.how_long),
        )
        db.add(seat)
        created.append(seat)
    if created:
        db.commit()
    return created


def send_demo_notifications(zx, booker, venues, bookings):
    """Publish 6 custom notifications to zx and zx_booker via Redis pub/sub.

    Requires Redis to be running (run.py auto-starts it) and a browser tab
    open on the notifications websocket to actually see them.
    """
    notes = [
        (zx.id, "booking_confirmed",
         "New booking on your venue",
         f"{bookings[0].name_event} was booked at {venues[0].name} "
         f"for {bookings[0].date:%b %d, %Y}.",
         "/my_bookings"),
        (zx.id, "venue_update",
         "Venue profile tip",
         "Add seat-section details to your larger venues to enable "
         "per-section ticket pricing.",
         "/venue.html"),
        (zx.id, "payout_reminder",
         "Payouts processed weekly",
         "This week's venue earnings have been added to your balance.",
         None),
        (booker.id, "event_reminder",
         "Your event is coming up",
         f"Don't forget: {bookings[1].name_event} at {venues[1].name} "
         f"starts {bookings[1].date:%b %d, %Y} at "
         f"{bookings[1].entry_time:%H:%M}.",
         "/my_bookings"),
        (booker.id, "seat_confirmed",
         "Seat booking confirmed",
         "Your seat is reserved. Show your booking QR at the entrance.",
         "/my_seat_bookings"),
        (booker.id, "promo",
         "Weekend flash sale",
         "Book seats on selected events this weekend and save 15%.",
         "/explore_events.html"),
    ]
    sent = 0
    for user_id, ntype, title, body, link in notes:
        notify_user(user_id, ntype, title, body, link=link)
        sent += 1
    return sent


def main():
    random.seed()
    Base.metadata.create_all(bind=engine)
    ensure_columns()

    db = SessionLocal()
    try:
        cache.connect()  # needed for notification publishing
        zx = get_or_create_user(db, ZX_EMAIL, ZX_USERNAME)
        booker = get_or_create_user(db, BOOKER_EMAIL, BOOKER_USERNAME)
        print(f"users: zx id={zx.id}, zx_booker id={booker.id}")

        # 5 venues owned by zx: 3 small + 2 large (skip if already seeded)
        existing = db.query(VenueModel).filter(VenueModel.user_id == zx.id).count()
        venues = db.query(VenueModel).filter(VenueModel.user_id == zx.id).all()
        if existing < 5:
            for i in range(existing, 5):
                db.add(make_venue(db, zx.id, i, large=(i >= 3)))
            db.commit()
            venues = db.query(VenueModel).filter(VenueModel.user_id == zx.id).all()
        print(f"venues owned by zx: {len(venues)}")

        # one confirmed booking per venue by zx_booker + one seat each
        bookings = db.query(BookingModel).filter(
            BookingModel.user_id == booker.id
        ).all()
        if len(bookings) < len(venues):
            for i, venue in enumerate(venues):
                if any(b.venue_id == venue.venue_id for b in bookings):
                    continue
                bookings.append(make_booking(db, booker.id, venue, i))
        print(f"bookings by zx_booker: {len(bookings)}")

        # 3 extra events: zx_booker re-books venues on later dates
        EXTRA_EVENTS = 3
        existing_events = db.query(BookingModel).filter(
            BookingModel.user_id == booker.id, BookingModel.status == "confirmed"
        ).count()
        if existing_events < len(venues) + EXTRA_EVENTS and venues:
            for j in range(EXTRA_EVENTS):
                venue = venues[j % len(venues)]
                if any(
                    b.venue_id == venue.venue_id and b.date.date()
                    == (datetime.now(timezone.utc) + timedelta(
                        days=10 + j * 7 + 60)).date()
                    for b in bookings
                ):
                    continue
                bookings.append(make_booking(
                    db, booker.id, venue, j, extra_days=60))
        print(f"events (confirmed bookings): {len(bookings)}")

        # seats: aim for 2-4 seats per event
        venue_by_id = {v.venue_id: v for v in venues}
        for booking in bookings:
            venue = venue_by_id.get(booking.venue_id)
            if not venue:
                continue
            want = random.randint(2, 4)
            have = db.query(SeatBooking).filter(
                SeatBooking.book_id == booking.book_id,
                SeatBooking.status == "booked",
            ).count()
            if have < want:
                book_seats(db, booker.id, booking, venue, want - have)
        seat_count = db.query(SeatBooking).filter(
            SeatBooking.user_id == booker.id, SeatBooking.status == "booked"
        ).count()
        print(f"seat bookings by zx_booker: {seat_count}")

        # 6 custom notifications for zx + zx_booker (needs Redis running)
        if cache.enabled:
            n = send_demo_notifications(zx, booker, venues, bookings)
            print(f"notifications published: {n}")
        else:
            print("notifications skipped: Redis is not running")

        print("\nDone. Log in as:")
        print(f"  owner : {ZX_USERNAME} / {PASSWORD}  ({ZX_EMAIL})")
        print(f"  renter: {BOOKER_USERNAME} / {PASSWORD}  ({BOOKER_EMAIL})")
    finally:
        db.close()


if __name__ == "__main__":
    sys.exit(main())
