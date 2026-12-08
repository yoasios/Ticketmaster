"""
Create more bookings from different users to populate events
"""
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from backend.utility.database import SessionLocal
from backend.models.user_data import User
from backend.models.venues_data import venues as VenuesModel
from backend.models.book_venue import book_venue as BookingModel
from backend.auth.hash import hash_password
from datetime import datetime, timedelta, timezone
import random

def create_more_events():
    """Create 10 more users and 50 bookings from them"""
    db = SessionLocal()
    try:
        # Get existing venues (owned by user 1)
        venues = db.query(VenuesModel).filter(VenuesModel.user_id == 1).limit(15).all()
        
        if len(venues) < 5:
            print("ERROR: Not enough venues available")
            return

        print(f"Found {len(venues)} venues from user 1")

        # Create 10 new users
        event_names = [
            "Summer Music Festival", "Tech Conference 2027", "Wedding Reception",
            "Corporate Retreat", "Charity Auction", "Art Gallery Opening",
            "Product Launch Party", "Networking Mixer", "Graduation Ball",
            "New Year Celebration", "Birthday Bash", "Comedy Night",
            "Fashion Show", "Book Signing", "Workshop Series"
        ]

        created_users = []
        for i in range(10):
            user = User(
                email=f"eventuser{i+1}@test.com",
                username=f"eventuser{i+1}",
                hash_password=hash_password("password123"),
                created_at=datetime.now(timezone.utc) - timedelta(days=random.randint(10, 100))
            )
            db.add(user)
            db.commit()
            db.refresh(user)
            created_users.append(user)
            print(f"Created user: {user.username} (ID: {user.id})")

        print(f"\nCreated {len(created_users)} new users")

        # Create 50 bookings from these users (using user 1's venues)
        print("\n=== Creating 50 Bookings ===")
        booking_count = 0
        for i in range(50):
            user = created_users[i % len(created_users)]
            venue = venues[i % len(venues)]

            # Generate booking date (mix of past, present, future)
            days_offset = random.randint(-60, 90)
            booking_date = datetime.now(timezone.utc) + timedelta(days=days_offset)
            entry_time = booking_date + timedelta(hours=random.randint(9, 18))

            # Calculate total price
            duration = random.randint(1, 8)
            total_price = venue.price_per_hour * duration

            booking = BookingModel(
                venue_id=venue.venue_id,
                user_id=user.id,
                how_long=duration,
                how_many_people=random.randint(10, min(venue.max_capacity, 100)),
                total_price=total_price,
                date=booking_date,
                name_event=event_names[i % len(event_names)],
                description=f"An exciting event at {venue.name}",
                entry_time=entry_time,
                status=random.choice(["confirmed", "confirmed", "confirmed", "completed", "cancelled"]),  # Weighted towards confirmed
                front_seat_price=random.randint(20, 100) if venue.front_seats else None,
                middle_seat_price=random.randint(15, 80) if venue.middle_seats else None,
                back_seat_price=random.randint(10, 60) if venue.back_seats else None
            )
            db.add(booking)
            db.commit()
            db.refresh(booking)
            booking_count += 1
            if booking_count % 10 == 0:
                print(f"Created {booking_count} bookings...")

        print(f"\n[OK] Created {booking_count} bookings from other users")

        # Summary
        total_bookings = db.query(BookingModel).count()
        confirmed_bookings = db.query(BookingModel).filter(BookingModel.status == "confirmed").count()
        other_user_bookings = db.query(BookingModel).filter(BookingModel.user_id != 1).count()

        print("\n=== Summary ===")
        print(f"Total bookings in database: {total_bookings}")
        print(f"Confirmed bookings: {confirmed_bookings}")
        print(f"Bookings from other users (not user 1): {other_user_bookings}")
        print("\n[OK] More events created successfully!")

    except Exception as e:
        print(f"Error: {e}")
        import traceback
        traceback.print_exc()
        db.rollback()
    finally:
        db.close()

if __name__ == "__main__":
    create_more_events()
