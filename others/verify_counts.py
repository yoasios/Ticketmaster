from sqlalchemy import create_engine, text, func
from backend.utility.database import DATABASE_URL

def verify_counts():
    engine = create_engine(DATABASE_URL)
    
    with engine.connect() as conn:
        # Count venues
        venue_count = conn.execute(text("SELECT COUNT(*) FROM venues")).scalar()
        print(f"Total venues: {venue_count}")
        
        # Count bookings
        booking_count = conn.execute(text("SELECT COUNT(*) FROM book_venue WHERE status = 'confirmed'")).scalar()
        print(f"Total confirmed bookings: {booking_count}")
        
        # Count distinct users
        user_count = conn.execute(text("SELECT COUNT(*) FROM user")).scalar()
        print(f"Total users: {user_count}")
        
        # Count seat bookings
        seat_booking_count = conn.execute(text("SELECT COUNT(*) FROM seat_bookings WHERE status = 'booked'")).scalar()
        print(f"Total seat bookings: {seat_booking_count}")
        
        # Count bookings per user
        bookings_per_user = conn.execute(text("""
            SELECT user_id, COUNT(*) as booking_count 
            FROM book_venue 
            GROUP BY user_id 
            ORDER BY booking_count DESC 
            LIMIT 10
        """)).fetchall()
        print(f"\nTop 10 users by booking count:")
        for user_id, count in bookings_per_user:
            print(f"  User {user_id}: {count} bookings")
        
        # Count venues per user
        venues_per_user = conn.execute(text("""
            SELECT user_id, COUNT(*) as venue_count 
            FROM venues 
            GROUP BY user_id 
            ORDER BY venue_count DESC 
            LIMIT 10
        """)).fetchall()
        print(f"\nTop 10 users by venue count:")
        for user_id, count in venues_per_user:
            print(f"  User {user_id}: {count} venues")
        
        # Count seat bookings per event
        seats_per_event = conn.execute(text("""
            SELECT book_id, COUNT(*) as seat_count 
            FROM seat_bookings 
            WHERE status = 'booked'
            GROUP BY book_id 
            ORDER BY seat_count DESC 
            LIMIT 10
        """)).fetchall()
        print(f"\nTop 10 events by seat count:")
        for book_id, count in seats_per_event:
            print(f"  Event {book_id}: {count} seats")

if __name__ == "__main__":
    verify_counts()