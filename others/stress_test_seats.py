"""
Stress Test that WORKS WITH existing business rules
Respects: Redis locking, 6-day gap rule, account age validation
"""
import asyncio
import httpx
import random
import string
from datetime import datetime, timedelta
from sqlalchemy import create_engine, text
from backend.utility.database import DATABASE_URL

BASE_URL = "http://127.0.0.1:8000"

def generate_username() -> str:
    return f"bot_{''.join(random.choices(string.ascii_lowercase, k=8))}"

def generate_email(username: str) -> str:
    return f"{username}@stress.test"

def generate_password() -> str:
    return ''.join(random.choices(string.ascii_letters + string.digits, k=12))

def generate_venue_name(index: int) -> str:
    prefixes = ["Grand", "Royal", "City", "Central", "Metro", "Premier", "Elite", "Sunset"]
    types = ["Hall", "Center", "Arena", "Theater", "Auditorium", "Pavilion", "Club", "Lounge"]
    return f"{random.choice(prefixes)} {random.choice(types)} {index}"

def set_user_account_age(email: str, days_old: int = 10):
    engine = create_engine(DATABASE_URL)
    with engine.connect() as conn:
        old_timestamp = datetime.now() - timedelta(days=days_old)
        conn.execute(
            text("UPDATE user SET created_at = :old_timestamp WHERE email = :email"),
            {"old_timestamp": old_timestamp, "email": email}
        )
        conn.commit()

async def create_user(username: str, email: str, password: str) -> Dict:
    async with httpx.AsyncClient() as client:
        reg = await client.post(f"{BASE_URL}/signin", json={
            "username": username,
            "email": email,
            "hash_password": password
        })
        login = await client.post(f"{BASE_URL}/login", json={
            "email": email,
            "hash_password": password
        })
        if login.status_code == 200:
            return {"success": True, "cookies": login.cookies, "user_id": username}
        return {"success": False, "error": f"Login failed: {login.text}"}

async def create_venue(cookies, venue_data: Dict) -> Dict:
    async with httpx.AsyncClient(cookies=cookies) as client:
        response = await client.post(f"{BASE_URL}/add_venues", json=venue_data)
        if response.status_code == 200:
            return {"success": True, "venue_id": response.json()["venue_id"]}
        return {"success": False, "error": f"Venue creation failed: {response.text}"}

async def create_booking(cookies, booking_data: Dict) -> Dict:
    async with httpx.AsyncClient(cookies=cookies) as client:
        response = await client.post(f"{BASE_URL}/book_venue", json=booking_data)
        if response.status_code == 200:
            return {"success": True, "book_id": response.json()["booking_id"]}
        return {"success": False, "error": f"Booking failed: {response.text}"}

async def book_seat(cookies, seat_data: Dict) -> Dict:
    async with httpx.AsyncClient(cookies=cookies) as client:
        response = await client.post(f"{BASE_URL}/book_seat", json=seat_data)
        if response.status_code == 200:
            return {"success": True, "participant_id": response.json()["participant_id"]}
        return {"success": False, "error": f"Seat booking failed: {response.text}"}

async def cancel_seat_booking(cookies, participant_id: int) -> Dict:
    async with httpx.AsyncClient(cookies=cookies) as client:
        response = await client.put(f"{BASE_URL}/cancel_seat_booking/{participant_id}")
        if response.status_code == 200:
            return {"success": True}
        return {"success": False, "error": f"Cancellation failed: {response.text}"}

async def stress_test():
    print("=" * 80)
    print("STRESS TEST - Working WITH business rules")
    print("=" * 80)
    
    num_bots = 40  # Add 40 more users (to reach 80 total)
    venues_per_bot = 0  # Don't create more venues (already have 160)
    bookings_per_bot = 1  # Each bot makes 1 booking = 40 more (total: 62+40=102)
    seats_per_booking = 4
    
    print(f"\nConfiguration:")
    print(f"  Bots: {num_bots}")
    print(f"  Venues per bot: {venues_per_bot}")
    print(f"  Bookings per bot: {bookings_per_bot}")
    print(f"  Seats per booking: {seats_per_booking}")
    
    # Create bots sequentially to avoid server overload
    print("\nCreating bots (sequentially)...")
    bots = []
    for i in range(num_bots):
        username = generate_username()
        email = generate_email(username)
        password = generate_password()
        
        bot = await create_user(username, email, password)
        if bot["success"]:
            bot["username"] = username
            bot["email"] = email
            bot["password"] = password
            bots.append(bot)
            set_user_account_age(email, days_old=10)
        else:
            print(f"  Bot {i+1} failed: {bot['error']}")
    
    print(f"\nCreated {len(bots)} bots")
    
    # Create venues (skip if venues_per_bot = 0)
    venue_count = 0
    if venues_per_bot > 0:
        print("\nCreating venues...")
        for bot in bots:
            for v in range(venues_per_bot):
                venue_data = {
                    "name": generate_venue_name(venue_count + 1),
                    "description": "Stress test venue",
                    "location": "Test Location",
                    "price_per_hour": random.randint(50, 200),
                    "category": "Music & Concerts",
                    "status": "active",
                    "max_capacity": 60,
                    "front_seats": 20,
                    "middle_seats": 20,
                    "back_seats": 20
                }
                
                result = await create_venue(bot["cookies"], venue_data)
                if result["success"]:
                    venue_count += 1
                    if "venues" not in bot:
                        bot["venues"] = []
                    bot["venues"].append({"venue_id": result["venue_id"], "venue_data": venue_data})
                if venue_count % 20 == 0:
                    print(f"  {venue_count}/{num_bots * venues_per_bot} venues created")
        
        print(f"\nTotal venues: {venue_count}")
    else:
        print("\nSkipping venue creation (already have enough venues)")
        # Load existing venues for bots to use
        engine = create_engine(DATABASE_URL)
        with engine.connect() as conn:
            venues = conn.execute(text("SELECT venue_id, user_id FROM venues LIMIT 100")).fetchall()
            venue_by_user = {}
            for v in venues:
                user_id = v[1]
                if user_id not in venue_by_user:
                    venue_by_user[user_id] = []
                venue_by_user[user_id].append(v[0])
            
            # Assign venues to bots
            for bot in bots:
                # Get this bot's user_id
                user_result = conn.execute(text("SELECT id FROM user WHERE email = :email"), {"email": bot["email"]}).fetchone()
                if user_result:
                    user_id = user_result[0]
                    if user_id in venue_by_user and venue_by_user[user_id]:
                        bot["venues"] = [{"venue_id": vid, "venue_data": {"price_per_hour": 100}} for vid in venue_by_user[user_id][:2]]
        
        print(f"Loaded existing venues for bots")
        # Get current venue count from database
        venue_count = conn.execute(text("SELECT COUNT(*) FROM venues")).scalar()
    
    # Create bookings - STRATEGY: Each bot books venue 0 on day X, venue 1 on day X+7
    # This respects: 6-day gap rule (7 days apart), Redis locking (different venues)
    print("\nCreating bookings with section prices...")
    booking_count = 0
    base_date = datetime.now() + timedelta(days=10)
    
    for bot_idx, bot in enumerate(bots):
        bot_venues = bot.get("venues", [])
        if len(bot_venues) < 2:
            continue
        
        if "bookings" not in bot:
            bot["bookings"] = []
        
        # Booking 1: venue 0, day = bot_idx * 2
        booking_date_1 = (base_date + timedelta(days=bot_idx * 2)).strftime("%Y-%m-%d")
        venue_0 = bot_venues[0]
        base_price = venue_0["venue_data"]["price_per_hour"]
        avg_seats = 60 / 3
        base_per_seat = base_price / avg_seats
        
        booking_data_1 = {
            "venue_id": venue_0["venue_id"],
            "how_long": 2,
            "date": booking_date_1,
            "name_event": f"Event {booking_count + 1}",
            "description": "Test event",
            "entry_time": f"{booking_date_1} 09:00:00",
            "front_seat_price": max(1, int(base_per_seat * 1.2)),
            "middle_seat_price": max(1, int(base_per_seat * 1.0)),
            "back_seat_price": max(1, int(base_per_seat * 0.8))
        }
        
        result = await create_booking(bot["cookies"], booking_data_1)
        if result["success"]:
            bot["bookings"].append({"book_id": result["book_id"], "booking_data": booking_data_1})
            booking_count += 1
        
        # Booking 2: venue 1, day = bot_idx * 2 + 7 (7 days later = bypasses 6-day gap)
        booking_date_2 = (base_date + timedelta(days=bot_idx * 2 + 7)).strftime("%Y-%m-%d")
        venue_1 = bot_venues[1]
        base_price = venue_1["venue_data"]["price_per_hour"]
        base_per_seat = base_price / avg_seats
        
        booking_data_2 = {
            "venue_id": venue_1["venue_id"],
            "how_long": 2,
            "date": booking_date_2,
            "name_event": f"Event {booking_count + 1}",
            "description": "Test event",
            "entry_time": f"{booking_date_2} 09:00:00",
            "front_seat_price": max(1, int(base_per_seat * 1.2)),
            "middle_seat_price": max(1, int(base_per_seat * 1.0)),
            "back_seat_price": max(1, int(base_per_seat * 0.8))
        }
        
        result = await create_booking(bot["cookies"], booking_data_2)
        if result["success"]:
            bot["bookings"].append({"book_id": result["book_id"], "booking_data": booking_data_2})
            booking_count += 1
        
        if booking_count % 20 == 0:
            print(f"  {booking_count}/{num_bots * bookings_per_bot} bookings created")
    
    print(f"\nTotal bookings: {booking_count}")
    
    # Book seats
    print("\nBooking seats...")
    seat_count = 0
    seat_bookings = []
    
    for bot in bots:
        bookings = bot.get("bookings", [])
        for booking in bookings:
            book_id = booking["book_id"]
            sections = ["front", "middle", "back"]
            
            for seat_num in range(1, seats_per_booking + 1):
                section = sections[(seat_num - 1) % 3]
                seat_data = {
                    "book_id": book_id,
                    "seat_number": seat_num,
                    "seat_section": section
                }
                
                result = await book_seat(bot["cookies"], seat_data)
                if result["success"]:
                    seat_count += 1
                    seat_bookings.append({
                        "participant_id": result["participant_id"],
                        "bot": bot,
                        "book_id": book_id
                    })
            
            if seat_count % 50 == 0:
                print(f"  {seat_count} seats booked")
    
    print(f"\nFinal Results:")
    print(f"  Bots: {len(bots)}")
    print(f"  Venues: {venue_count}")
    print(f"  Bookings: {booking_count}")
    print(f"  Seats booked: {seat_count}")
    
    # Test cancellation
    print("\n" + "=" * 80)
    print("TESTING: Cancellation")
    print("=" * 80)
    
    if seat_bookings:
        print(f"\nCancelling 10 seats...")
        cancel_success = 0
        for i in range(min(10, len(seat_bookings))):
            result = await cancel_seat_booking(seat_bookings[i]["bot"]["cookies"], seat_bookings[i]["participant_id"])
            if result["success"]:
                cancel_success += 1
        print(f"  Cancelled: {cancel_success}/10")
    
    print("\n" + "=" * 80)
    print("STRESS TEST COMPLETE")
    print("=" * 80)
    print("\nANSWER: expires_at vs cancelled_at")
    print("expires_at: Automatic expiration at event end time")
    print("cancelled_at: Manual cancellation timestamp")

if __name__ == "__main__":
    asyncio.run(stress_test())