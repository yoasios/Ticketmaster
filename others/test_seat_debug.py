import asyncio
import httpx
import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from datetime import datetime, timedelta
from sqlalchemy import create_engine, text
from backend.utility.database import DATABASE_URL

BASE_URL = "http://127.0.0.1:8000"

async def test_seat_booking():
    print("Testing seat booking with debug info...")
    
    # Create a user
    async with httpx.AsyncClient() as client:
        username = "testuser"
        email = "test@test.com"
        password = "test123"
        
        # Register
        reg = await client.post(f"{BASE_URL}/signin", json={
            "username": username,
            "email": email,
            "hash_password": password
        })
        print(f"Register status: {reg.status_code}")
        
        # Set account age to 10 days
        engine = create_engine(DATABASE_URL)
        with engine.connect() as conn:
            old_timestamp = datetime.now() - timedelta(days=10)
            conn.execute(
                text("UPDATE user SET created_at = :old_timestamp WHERE email = :email"),
                {"old_timestamp": old_timestamp, "email": email}
            )
            conn.commit()
        print("Set account age to 10 days")
        
        # Login
        login = await client.post(f"{BASE_URL}/login", json={
            "email": email,
            "hash_password": password
        })
        
        if login.status_code != 200:
            print(f"Login failed: {login.text}")
            return
        
        print(f"Login successful")
        cookies = login.cookies
        
        # Get a booking
        async with httpx.AsyncClient(cookies=cookies) as auth_client:
            # First create a venue
            import random
            venue_data = {
                "name": f"Test Venue {random.randint(1000, 9999)}",
                "description": "Test",
                "location": "Test",
                "price_per_hour": 100,
                "category": "Music & Concerts",
                "status": "active",
                "max_capacity": 60,
                "front_seats": 20,
                "middle_seats": 20,
                "back_seats": 20
            }
            
            venue_resp = await auth_client.post(f"{BASE_URL}/add_venues", json=venue_data)
            if venue_resp.status_code != 200:
                print(f"Venue creation failed: {venue_resp.text}")
                return
            
            venue_id = venue_resp.json()["venue_id"]
            print(f"Venue created: {venue_id}")
            
            # Create a booking
            booking_date = (datetime.now() + timedelta(days=10)).strftime("%Y-%m-%d")
            booking_data = {
                "venue_id": venue_id,
                "how_long": 2,
                "date": booking_date,
                "name_event": "Test Event",
                "description": "Test",
                "entry_time": f"{booking_date} 09:00:00"
            }
            
            booking_resp = await auth_client.post(f"{BASE_URL}/book_venue", json=booking_data)
            if booking_resp.status_code != 200:
                print(f"Booking creation failed: {booking_resp.text}")
                return
            
            book_id = booking_resp.json()["booking_id"]
            print(f"Booking created: {book_id}")
            
            # Try to book a seat
            seat_data = {
                "book_id": book_id,
                "seat_number": 1,
                "seat_section": "front"
            }
            
            seat_resp = await auth_client.post(f"{BASE_URL}/book_seat", json=seat_data)
            print(f"\nSeat booking response status: {seat_resp.status_code}")
            print(f"Seat booking response body: {seat_resp.text}")

if __name__ == "__main__":
    asyncio.run(test_seat_booking())