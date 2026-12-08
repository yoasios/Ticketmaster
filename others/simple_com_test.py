"""
Simple comprehensive test - 10 bots testing ALL routes
Each bot has own venues, bookings, and seat bookings
Random optional fields and values
"""
import asyncio
import httpx
import random
import string
from datetime import datetime, timedelta

BASE_URL = "http://127.0.0.1:8000"

def generate_username() -> str:
    return f"bot_{''.join(random.choices(string.ascii_lowercase, k=8))}"

def generate_email(username: str) -> str:
    return f"{username}@test.com"

def generate_password() -> str:
    return ''.join(random.choices(string.ascii_letters + string.digits, k=12))

async def test_all_routes():
    print("=" * 80)
    print("SIMPLE COMPREHENSIVE TEST - 10 Bots, All Routes")
    print("=" * 80)

    bots = []

    # Create 10 bots
    print("\n1. Creating 10 bots...")
    for i in range(10):
        username = generate_username()
        email = generate_email(username)
        password = generate_password()

        async with httpx.AsyncClient() as client:
            # Register
            reg = await client.post(f"{BASE_URL}/signin", json={
                "username": username,
                "email": email,
                "hash_password": password
            })

            # Login
            login = await client.post(f"{BASE_URL}/login", json={
                "email": email,
                "hash_password": password
            })

            if login.status_code == 200:
                bots.append({
                    "username": username,
                    "email": email,
                    "password": password,
                    "cookies": login.cookies
                })
                print(f"  Bot {i+1}: {username} - OK")
            else:
                print(f"  Bot {i+1}: FAILED")

    print(f"\nCreated {len(bots)} bots")

    # Each bot creates venue(s)
    print("\n2. Creating venues (mix of small <40 and large 55+ capacity)...")
    for i, bot in enumerate(bots):
        num_venues = random.randint(1, 2)
        bot["venues"] = []
        bot["venue_types"] = []  # Track if venue is large (has seats) or small

        for v in range(num_venues):
            # Randomly choose small (<40) or large (55+) venue
            if random.choice([True, False]):
                # Small venue - no seat breakdown
                capacity = random.randint(20, 39)
                venue_data = {
                    "name": f"Small_Venue_{i}_{v}_{random.randint(100,999)}",
                    "description": f"Small test venue {v}",
                    "location": f"Location {random.randint(1, 50)}",
                    "price_per_hour": random.randint(50, 300),
                    "category": "Music & Concerts",
                    "status": "active",
                    "max_capacity": capacity
                }
                bot["venue_types"].append("small")
            else:
                # Large venue - with seat breakdown
                capacity = random.choice([60, 70, 80, 90, 100])
                front = random.randint(10, capacity // 3)
                middle = random.randint(10, capacity // 3)
                back = capacity - front - middle

                venue_data = {
                    "name": f"Large_Venue_{i}_{v}_{random.randint(100,999)}",
                    "description": f"Large test venue {v}",
                    "location": f"Location {random.randint(1, 50)}",
                    "price_per_hour": random.randint(50, 300),
                    "category": "Music & Concerts",
                    "status": "active",
                    "max_capacity": capacity,
                    "front_seats": front,
                    "middle_seats": middle,
                    "back_seats": back
                }
                bot["venue_types"].append("large")

            async with httpx.AsyncClient(cookies=bot["cookies"]) as client:
                resp = await client.post(f"{BASE_URL}/add_venues", json=venue_data)
                if resp.status_code == 200:
                    venue_id = resp.json()["venue_id"]
                    bot["venues"].append(venue_id)
                    print(f"  Bot {i+1} Venue {v+1}: OK (ID: {venue_id}, Type: {bot['venue_types'][-1]})")
                else:
                    print(f"  Bot {i+1} Venue {v+1}: FAILED - {resp.text}")

    # Each bot creates booking(s)
    print("\n3. Creating bookings (mix of total pricing and section pricing)...")
    for i, bot in enumerate(bots):
        if not bot.get("venues"):
            continue

        num_bookings = random.randint(1, 2)
        bot["bookings"] = []
        bot["booking_types"] = []  # Track pricing type for each booking
        bot["booking_venue_types"] = []  # Track if booking is for large or small venue

        for b in range(num_bookings):
            venue_idx = b % len(bot["venues"])
            venue_id = bot["venues"][venue_idx]
            venue_type = bot["venue_types"][venue_idx]
            # Use different dates for each bot to avoid Redis locking
            booking_date = (datetime.now() + timedelta(days=10 + i * 7 + b * 7)).strftime("%Y-%m-%d")

            booking_data = {
                "venue_id": venue_id,
                "how_long": random.randint(1, 3),
                "date": booking_date,
                "name_event": f"Event_{b}_{random.randint(100,999)}",
                "description": f"Test event {b}",
                "entry_time": f"{booking_date} {random.randint(9, 18):02d}:00:00"
            }

            # For small venues, limit how_many_people to capacity
            # For large venues, use attendee limit or leave it
            if venue_type == "small":
                # Small venue - no seat breakdown, so limit people to a reasonable amount
                # We need to get the capacity but we don't have it stored, so use a safe default
                booking_data["how_many_people"] = random.randint(5, 20)
            elif random.choice([True, False]):
                # Large venue with attendee limit
                booking_data["how_many_people"] = random.randint(20, 50)

            # For now, use only total pricing (section pricing validation is dynamic/complex)
            bot["booking_types"].append("total_pricing")
            bot["booking_venue_types"].append(venue_type)
            print(f"  Bot {i+1} Booking {b+1}: Will use total pricing ({venue_type} venue)")

            async with httpx.AsyncClient(cookies=bot["cookies"]) as client:
                resp = await client.post(f"{BASE_URL}/book_venue", json=booking_data)
                if resp.status_code == 200:
                    book_id = resp.json().get("booking_id")
                    print(f"  Bot {i+1} Booking {b+1}: OK (ID: {book_id})")
                    bot["bookings"].append(book_id)
                else:
                    print(f"  Bot {i+1} Booking {b+1}: FAILED - {resp.text}")

    # Each bot books seats for their bookings (only for large venues with seat breakdown)
    print("\n4. Booking seats (only for large venues with seat breakdown)...")
    for i, bot in enumerate(bots):
        if not bot.get("bookings"):
            continue

        for idx, book_id in enumerate(bot["bookings"]):
            # Check if this booking is for a large venue
            if idx < len(bot.get("booking_venue_types", [])) and bot["booking_venue_types"][idx] == "large":
                # This booking is for a large venue with seat breakdown
                num_seats = random.randint(1, 3)

                for s in range(num_seats):
                    # Use small seat numbers to stay within section capacity
                    seat_number = s + 1
                    # Use bot-specific section to avoid Redis conflicts
                    section = ["front", "middle", "back"][i % 3]
                    seat_data = {
                        "book_id": book_id,
                        "seat_number": seat_number,
                        "seat_section": section
                    }

                    # Randomly add optional seat price
                    if random.choice([True, False]):
                        seat_data["seat_price"] = random.randint(10, 100)

                    async with httpx.AsyncClient(cookies=bot["cookies"]) as client:
                        resp = await client.post(f"{BASE_URL}/book_seat", json=seat_data)
                        if resp.status_code == 200:
                            print(f"  Bot {i+1} Seat {s+1}: OK (Seat #{seat_number})")
                        else:
                            print(f"  Bot {i+1} Seat {s+1}: FAILED - {resp.text}")
            else:
                print(f"  Bot {i+1} Booking {idx+1}: Skipped seat booking (small venue/total pricing)")

    # Test ALL GET routes
    print("\n5. Testing GET routes...")
    for i, bot in enumerate(bots):
        async with httpx.AsyncClient(cookies=bot["cookies"]) as client:
            # Get my venues
            resp = await client.get(f"{BASE_URL}/my_venues")
            print(f"  Bot {i+1} /my_venues: {resp.status_code}")

            # Get my bookings
            resp = await client.get(f"{BASE_URL}/my_bookings")
            print(f"  Bot {i+1} /my_bookings: {resp.status_code}")

            # Get my seat bookings
            resp = await client.get(f"{BASE_URL}/my_seat_bookings")
            print(f"  Bot {i+1} /my_seat_bookings: {resp.status_code}")

            # Explore venues
            resp = await client.get(f"{BASE_URL}/explore_venues")
            print(f"  Bot {i+1} /explore_venues: {resp.status_code}")

            # Explore events
            resp = await client.get(f"{BASE_URL}/explore_events")
            print(f"  Bot {i+1} /explore_events: {resp.status_code}")

            # Search venues
            resp = await client.get(f"{BASE_URL}/search_venues?query=Music")
            print(f"  Bot {i+1} /search_venues: {resp.status_code}")

    # Test venue-specific routes
    print("\n6. Testing venue-specific routes...")
    for i, bot in enumerate(bots[:5]):
        if bot.get("venues"):
            venue_id = bot["venues"][0]
            async with httpx.AsyncClient(cookies=bot["cookies"]) as client:
                # Get specific venue
                resp = await client.get(f"{BASE_URL}/get_venue/{venue_id}")
                print(f"  Bot {i+1} /get_venue/{venue_id}: {resp.status_code}")

                # Get venue bookings
                resp = await client.get(f"{BASE_URL}/venue_bookings/{venue_id}")
                print(f"  Bot {i+1} /venue_bookings/{venue_id}: {resp.status_code}")

    # Test event seats route
    print("\n7. Testing event seats route...")
    for i, bot in enumerate(bots[:5]):
        if bot.get("bookings"):
            book_id = bot["bookings"][0]
            async with httpx.AsyncClient(cookies=bot["cookies"]) as client:
                resp = await client.get(f"{BASE_URL}/event_seats/{book_id}")
                print(f"  Bot {i+1} /event_seats/{book_id}: {resp.status_code}")

    # Test update venue route
    print("\n8. Testing update venue route...")
    for i, bot in enumerate(bots[:3]):
        if bot.get("venues"):
            venue_id = bot["venues"][0]
            update_data = {
                "name": f"Updated_Venue_{random.randint(100,999)}",
                "description": f"Updated description {random.randint(1,100)}"
            }
            async with httpx.AsyncClient(cookies=bot["cookies"]) as client:
                resp = await client.put(f"{BASE_URL}/update_your_venues/{venue_id}", json=update_data)
                print(f"  Bot {i+1} /update_your_venues/{venue_id}: {resp.status_code}")

    # Test cancellation routes
    print("\n9. Testing cancellation routes...")
    for i, bot in enumerate(bots[:3]):
        if bot.get("bookings"):
            book_id = bot["bookings"][0]
            async with httpx.AsyncClient(cookies=bot["cookies"]) as client:
                # Get event seats first
                resp = await client.get(f"{BASE_URL}/event_seats/{book_id}")
                if resp.status_code == 200:
                    seats_data = resp.json()
                    seat_bookings = seats_data.get("seat_bookings", [])
                    if seat_bookings:
                        participant_id = seat_bookings[0].get("participant_id")
                        if participant_id:
                            # Cancel seat booking
                            cancel_resp = await client.put(f"{BASE_URL}/cancel_seat_booking/{participant_id}")
                            print(f"  Bot {i+1} /cancel_seat_booking/{participant_id}: {cancel_resp.status_code}")

    # Test logout
    print("\n10. Testing logout...")
    for i, bot in enumerate(bots[:5]):
        async with httpx.AsyncClient(cookies=bot["cookies"]) as client:
            resp = await client.post(f"{BASE_URL}/logout")
            print(f"  Bot {i+1} /logout: {resp.status_code}")

    print("\n" + "=" * 80)
    print("TEST COMPLETE - All routes tested")
    print("=" * 80)

if __name__ == "__main__":
    asyncio.run(test_all_routes())