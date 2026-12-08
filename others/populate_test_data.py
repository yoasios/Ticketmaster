"""
Populate test data for zx@gmail.com user
Creates 15 venues and 15 bookings
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.utility.database import SessionLocal
from backend.models.user_data import User
from backend.models.venues_data import venues as VenuesModel
from backend.models.book_venue import book_venue as BookingModel
from datetime import datetime, timedelta, timezone
import random

def populate_test_data():
    """Create 15 venues and 15 bookings for zx@gmail.com"""
    db = SessionLocal()
    try:
        # Get the user
        user = db.query(User).filter(User.email == "zx@gmail.com").first()
        if not user:
            print("ERROR: User zx@gmail.com not found. Run setup_test_user.py first.")
            return

        print(f"Found user: {user.username} (ID: {user.id})")

        # Check if user already has venues
        existing_venues = db.query(VenuesModel).filter(VenuesModel.user_id == user.id).all()
        if len(existing_venues) >= 15:
            print(f"User already has {len(existing_venues)} venues. Skipping venue creation.")
            created_venues = existing_venues[:15]
        else:
            # Create 15 venues
            venue_categories = ["Concert Hall", "Conference Room", "Sports Arena", "Wedding Venue", "Party Hall"]
            venue_locations = ["New York", "Los Angeles", "Chicago", "Houston", "Miami", "Seattle", "Denver", "Boston"]
            venue_names = [
                "Grand Center", "Elite Space", "Premier Hall", "Royal Garden", "Sunset Plaza",
                "Ocean View", "Mountain Retreat", "City Center", "The Loft", "Skyline Tower",
                "Golden Gate", "Emerald Bay", "Crystal Palace", "Diamond Lounge", "Pearl Harbor"
            ]

            print("\n=== Creating 15 Venues ===")
            created_venues = []
            for i in range(15):
                name = f"{venue_names[i]} {i+1}"
                venue = VenuesModel(
                    name=name,
                    description=f"A beautiful {random.choice(venue_categories)} perfect for events.",
                    location=random.choice(venue_locations),
                    price_per_hour=random.randint(50, 500),
                    category=random.choice(venue_categories),
                    status="active",
                    user_id=user.id,
                    max_capacity=random.choice([50, 100, 200, 500]),
                    front_seats=random.randint(10, 50) if random.choice([True, False]) else None,
                    middle_seats=random.randint(10, 50) if random.choice([True, False]) else None,
                    back_seats=random.randint(10, 50) if random.choice([True, False]) else None
                )
                db.add(venue)
                db.commit()
                db.refresh(venue)
                created_venues.append(venue)
                print(f"Created venue {i+1}: {name} (ID: {venue.venue_id})")

            print(f"\n[OK] Created {len(created_venues)} venues for zx@gmail.com")

        # Create 15 bookings for this user (booking venues from other users)
        # First, get some venues from other users
        other_venues = db.query(VenuesModel).filter(VenuesModel.user_id != user.id).limit(20).all()

        if len(other_venues) < 15:
            print(f"WARNING: Only {len(other_venues)} venues from other users available.")
            print("Creating bookings for own venues as fallback...")

        print("\n=== Creating 15 Bookings ===")
        event_names = [
            "Annual Conference", "Music Festival", "Wedding Reception", "Birthday Party",
            "Corporate Meeting", "Product Launch", "Charity Gala", "Art Exhibition",
            "Networking Event", "Team Building", "Graduation Ceremony", "Fashion Show",
            "Tech Meetup", "Book Launch", "New Year Party"
        ]

        bookings_to_create = min(15, len(other_venues)) if len(other_venues) >= 15 else 15
        venues_for_booking = other_venues[:15] if len(other_venues) >= 15 else (other_venues + created_venues[:15-len(other_venues)])

        for i in range(bookings_to_create):
            venue = venues_for_booking[i] if i < len(venues_for_booking) else created_venues[i % len(created_venues)]

            # Generate booking date (some past, some future)
            days_offset = random.randint(-30, 60)
            booking_date = datetime.now(timezone.utc) + timedelta(days=days_offset)
            entry_time = booking_date + timedelta(hours=random.randint(9, 18))

            # Calculate total price
            duration = random.randint(1, 5)
            total_price = venue.price_per_hour * duration

            booking = BookingModel(
                venue_id=venue.venue_id,
                user_id=user.id,
                how_long=duration,
                how_many_people=random.randint(10, venue.max_capacity),
                total_price=total_price,
                date=booking_date,
                name_event=event_names[i],
                description=f"A wonderful event at {venue.name}",
                entry_time=entry_time,
                status=random.choice(["confirmed", "completed", "cancelled"]),
                created_at=datetime.now(timezone.utc),
                front_seat_price=random.randint(10, 50) if venue.front_seats else None,
                middle_seat_price=random.randint(10, 50) if venue.middle_seats else None,
                back_seat_price=random.randint(10, 50) if venue.back_seats else None
            )
            db.add(booking)
            db.commit()
            db.refresh(booking)
            print(f"Created booking {i+1}: {event_names[i]} at {venue.name} (ID: {booking.book_id})")

        print(f"\n[OK] Created {bookings_to_create} bookings for zx@gmail.com")

        # Summary
        total_venues = db.query(VenuesModel).filter(VenuesModel.user_id == user.id).count()
        total_bookings = db.query(BookingModel).filter(BookingModel.user_id == user.id).count()

        print("\n=== Summary ===")
        print(f"Total venues owned by zx@gmail.com: {total_venues}")
        print(f"Total bookings made by zx@gmail.com: {total_bookings}")
        print("\n[OK] Test data population complete!")

    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    populate_test_data()
