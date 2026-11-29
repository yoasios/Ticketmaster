"""
Security and Authorization Testing
Tests access control, privilege escalation, and data isolation
"""
import asyncio
import httpx
from typing import List, Dict, Tuple
from tests.simulated_user import SimulatedUser, UserFactory
from tests.test_data import TestDataGenerator
from tests.authentication import AuthenticationManager
from tests.config import config
from tests.test_helpers import set_user_account_age


class SecurityTest:
    """Test security boundaries and authorization"""
    
    def __init__(self):
        self.auth_manager = AuthenticationManager()
        self.data_generator = TestDataGenerator()
        self.results: List[Dict] = []
    
    def record_result(self, test_name: str, passed: bool, details: str = ""):
        """Record a test result"""
        self.results.append({
            "test_name": test_name,
            "passed": passed,
            "details": details,
            "timestamp": None
        })
    
    async def test_user_cannot_access_other_user_venues(self) -> Tuple[bool, str]:
        """Test that User A cannot view User B's venues"""
        user_a = UserFactory.create_user("security_user_a")
        user_b = UserFactory.create_user("security_user_b")
        
        await self.auth_manager.register_user(user_a)
        await self.auth_manager.register_user(user_b)
        
        # User A creates a venue
        venue_data = self.data_generator.generate_venue_data(user_id=1)
        response_a = await user_a.client.post(
            f"{config.base_url}/add_venues",
            json=venue_data
        )
        
        # User B tries to view User A's venues
        response_b = await user_b.client.get(f"{config.base_url}/view_your_venues")
        
        await user_a.close()
        await user_b.close()
        
        # User B should only see their own venues (empty list if they have none)
        if response_b.status_code == 200:
            venues_b = response_b.json()
            if isinstance(venues_b, list) and len(venues_b) == 0:
                self.record_result("User Isolation - Venue Access", True, "User B cannot see User A's venues")
                return True, "User B cannot see User A's venues"
            else:
                self.record_result("User Isolation - Venue Access", False, f"User B sees {len(venues_b)} venues (should be 0)")
                return False, f"User B sees {len(venues_b)} venues (should be 0)"
        else:
            self.record_result("User Isolation - Venue Access", False, f"Status: {response_b.status_code}")
            return False, f"Status: {response_b.status_code}"
    
    async def test_user_cannot_modify_other_user_venue(self) -> Tuple[bool, str]:
        """Test that User A cannot modify User B's venue"""
        user_a = UserFactory.create_user("security_mod_a")
        user_b = UserFactory.create_user("security_mod_b")
        
        await self.auth_manager.register_user(user_a)
        await self.auth_manager.register_user(user_b)
        
        # User A creates a venue
        venue_data = self.data_generator.generate_venue_data(user_id=1)
        response_a = await user_a.client.post(
            f"{config.base_url}/add_venues",
            json=venue_data
        )
        
        venue_id = response_a.json().get("venue_id") if response_a.status_code == 200 else None
        
        if venue_id:
            # User B tries to update User A's venue
            response_b = await user_b.client.put(
                f"{config.base_url}/update_your_venues/{venue_id}",
                json={"name": "Modified Name"}
            )
            
            await user_a.close()
            await user_b.close()
            
            if response_b.status_code == 404:
                self.record_result("User Isolation - Venue Modification", True, "User B cannot modify User A's venue")
                return True, "User B cannot modify User A's venue"
            else:
                self.record_result("User Isolation - Venue Modification", False, f"Expected 404, got {response_b.status_code}")
                return False, f"Expected 404, got {response_b.status_code}"
        else:
            await user_a.close()
            await user_b.close()
            self.record_result("User Isolation - Venue Modification", False, "Failed to create test venue")
            return False, "Failed to create test venue"
    
    async def test_unauthenticated_user_rejected(self) -> Tuple[bool, str]:
        """Test that unauthenticated users are rejected from protected endpoints"""
        endpoints = [
            ("GET", "/view_your_venues"),
            ("POST", "/add_venues"),
            ("GET", "/explore_venues"),
        ]
        
        all_passed = True
        results = []
        
        for method, endpoint in endpoints:
            async with httpx.AsyncClient(timeout=config.request_timeout) as client:
                if method == "GET":
                    response = await client.get(f"{config.base_url}{endpoint}")
                else:
                    response = await client.post(f"{config.base_url}{endpoint}", json={})
                
                if response.status_code == 401:
                    results.append(f"{endpoint}: OK")
                else:
                    results.append(f"{endpoint}: FAIL (got {response.status_code})")
                    all_passed = False
        
        details = "; ".join(results)
        if all_passed:
            self.record_result("Unauthenticated Access Control", True, details)
            return True, details
        else:
            self.record_result("Unauthenticated Access Control", False, details)
            return False, details
    
    async def test_invalid_token_rejected(self) -> Tuple[bool, str]:
        """Test that invalid tokens are rejected"""
        async with httpx.AsyncClient(timeout=config.request_timeout) as client:
            client.cookies.set(config.cookie_name, "invalid_token_12345")
            response = await client.get(f"{config.base_url}/protected")
            
            if response.status_code == 401:
                self.record_result("Invalid Token Rejection", True, "Invalid token correctly rejected")
                return True, "Invalid token correctly rejected"
            else:
                self.record_result("Invalid Token Rejection", False, f"Expected 401, got {response.status_code}")
                return False, f"Expected 401, got {response.status_code}"
    
    async def test_expired_token_rejected(self) -> Tuple[bool, str]:
        """Test that expired tokens are rejected"""
        # Create a user and get a valid token
        user = UserFactory.create_user("security_expired_1")
        await self.auth_manager.register_user(user)
        
        # Manually create an expired token (this is a simulation)
        # In real scenario, we'd wait for token to expire
        # For now, we'll test with a malformed token to simulate expiration handling
        
        import jwt
        import time
        from dotenv import load_dotenv
        import os
        
        load_dotenv()
        secret_key = os.getenv("SECRET_KEY", "your-secret-key")
        
        # Create token with past expiration
        expired_payload = {
            "user_id": 1,
            "role": "user",
            "exp": int(time.time()) - 3600  # Expired 1 hour ago
        }
        
        try:
            expired_token = jwt.encode(expired_payload, secret_key, algorithm="HS256")
            
            async with httpx.AsyncClient(timeout=config.request_timeout) as client:
                client.cookies.set(config.cookie_name, expired_token)
                response = await client.get(f"{config.base_url}/protected")
                
                await user.close()
                
                if response.status_code == 401:
                    self.record_result("Expired Token Rejection", True, "Expired token correctly rejected")
                    return True, "Expired token correctly rejected"
                else:
                    self.record_result("Expired Token Rejection", False, f"Expected 401, got {response.status_code}")
                    return False, f"Expected 401, got {response.status_code}"
        except Exception as e:
            await user.close()
            self.record_result("Expired Token Rejection", False, f"Error: {str(e)}")
            return False, f"Error: {str(e)}"
    
    async def test_sql_injection_attempt(self) -> Tuple[bool, str]:
        """Test that SQL injection attempts are handled safely"""
        user = UserFactory.create_user("security_sql_1")
        await self.auth_manager.register_user(user)
        
        # Try SQL injection in venue name
        malicious_data = self.data_generator.generate_venue_data(user_id=1)
        malicious_data["name"] = "'; DROP TABLE venues; --"
        
        response = await user.client.post(
            f"{config.base_url}/add_venues",
            json=malicious_data
        )
        
        await user.close()
        
        # The request should either be rejected or handled safely
        # It should not cause a database error that crashes the app
        if response.status_code in [200, 400, 422]:
            self.record_result("SQL Injection Protection", True, "SQL injection attempt handled safely")
            return True, "SQL injection attempt handled safely"
        else:
            self.record_result("SQL Injection Protection", False, f"Unexpected status: {response.status_code}")
            return False, f"Unexpected status: {response.status_code}"
    
    async def test_cross_user_venue_access_by_id(self) -> Tuple[bool, str]:
        """Test that users cannot access venues by guessing IDs"""
        user_a = UserFactory.create_user("security_id_a")
        user_b = UserFactory.create_user("security_id_b")

        await self.auth_manager.register_user(user_a)
        await self.auth_manager.register_user(user_b)

        # User A creates a venue
        venue_data = self.data_generator.generate_venue_data(user_id=1)
        response_a = await user_a.client.post(
            f"{config.base_url}/add_venues",
            json=venue_data
        )

        venue_id = response_a.json().get("venue_id") if response_a.status_code == 200 else 1

        # User B tries to update by guessing the venue_id
        response_b = await user_b.client.put(
            f"{config.base_url}/update_your_venues/{venue_id}",
            json={"name": "Hacked Name"}
        )

        await user_a.close()
        await user_b.close()

        if response_b.status_code == 404:
            self.record_result("ID-based Access Control", True, "User B cannot access venue by ID")
            return True, "User B cannot access venue by ID"
        else:
            self.record_result("ID-based Access Control", False, f"Expected 404, got {response_b.status_code}")
            return False, f"Expected 404, got {response_b.status_code}"

    async def test_unauthenticated_booking_rejected(self) -> Tuple[bool, str]:
        """Test that unauthenticated users cannot book venues"""
        async with httpx.AsyncClient(timeout=config.request_timeout) as client:
            response = await client.post(
                f"{config.base_url}/book_venue",
                json={
                    "venue_id": 1,
                    "how_long": 2,
                    "date": "2026-12-01",
                    "name_event": "Test",
                    "description": "Test",
                    "entry_time": "2026-12-01 09:00:00",
                    "per_seat_price": 10
                }
            )

            if response.status_code == 401:
                self.record_result("Unauthenticated Booking", True, "Unauthenticated booking correctly rejected")
                return True, "Unauthenticated booking correctly rejected"
            else:
                self.record_result("Unauthenticated Booking", False, f"Expected 401, got {response.status_code}")
                return False, f"Expected 401, got {response.status_code}"

    async def test_user_cannot_view_other_user_bookings(self) -> Tuple[bool, str]:
        """Test that User A cannot view User B's bookings"""
        user_a = UserFactory.create_user("security_booking_a")
        user_b = UserFactory.create_user("security_booking_b")

        await self.auth_manager.register_user(user_a)
        await self.auth_manager.register_user(user_b)
        
        # Set account age to 10 days for both users to bypass 5-day validation
        set_user_account_age(user_a.email, days_old=10)
        set_user_account_age(user_b.email, days_old=10)

        # User B creates a venue and booking
        venue_data = self.data_generator.generate_venue_data(user_id=2)
        venue_data["max_capacity"] = 30
        venue_data["front_seats"] = None
        venue_data["middle_seats"] = None
        venue_data["back_seats"] = None

        venue_response = await user_b.client.post(f"{config.base_url}/add_venues", json=venue_data)
        if venue_response.status_code != 200:
            await user_a.close()
            await user_b.close()
            self.record_result("Booking Isolation - View", False, "Failed to create venue")
            return False, "Failed to create venue"

        venue_id = venue_response.json()["venue_id"]

        from datetime import datetime, timedelta
        future_date = (datetime.now() + timedelta(days=10)).strftime("%Y-%m-%d")
        future_datetime = (datetime.now() + timedelta(days=10, hours=9)).strftime("%Y-%m-%d %H:%M:%S")

        booking_data = {
            "venue_id": venue_id,
            "how_long": 2,
            "date": future_date,
            "name_event": "Test Event",
            "description": "Test",
            "entry_time": future_datetime,
            "per_seat_price": 10
        }

        await user_b.client.post(f"{config.base_url}/book_venue", json=booking_data)

        # User A tries to view User B's bookings
        response_a = await user_a.client.get(f"{config.base_url}/my_bookings")

        await user_a.close()
        await user_b.close()

        if response_a.status_code == 200:
            bookings_a = response_a.json().get("bookings", [])
            if len(bookings_a) == 0:
                self.record_result("Booking Isolation - View", True, "User A cannot see User B's bookings")
                return True, "User A cannot see User B's bookings"
            else:
                self.record_result("Booking Isolation - View", False, f"User A sees {len(bookings_a)} bookings (should be 0)")
                return False, f"User A sees {len(bookings_a)} bookings (should be 0)"
        else:
            self.record_result("Booking Isolation - View", False, f"Status: {response_a.status_code}")
            return False, f"Status: {response_a.status_code}"

    async def test_user_cannot_cancel_other_user_booking(self) -> Tuple[bool, str]:
        """Test that User A cannot cancel User B's booking"""
        user_a = UserFactory.create_user("security_cancel_a")
        user_b = UserFactory.create_user("security_cancel_b")

        await self.auth_manager.register_user(user_a)
        await self.auth_manager.register_user(user_b)
        
        # Set account age to 10 days for both users to bypass 5-day validation
        set_user_account_age(user_a.email, days_old=10)
        set_user_account_age(user_b.email, days_old=10)

        # User B creates a venue and booking
        venue_data = self.data_generator.generate_venue_data(user_id=2)
        venue_data["max_capacity"] = 30
        venue_data["front_seats"] = None
        venue_data["middle_seats"] = None
        venue_data["back_seats"] = None

        venue_response = await user_b.client.post(f"{config.base_url}/add_venues", json=venue_data)
        if venue_response.status_code != 200:
            await user_a.close()
            await user_b.close()
            self.record_result("Booking Isolation - Cancel", False, "Failed to create venue")
            return False, "Failed to create venue"

        venue_id = venue_response.json()["venue_id"]

        from datetime import datetime, timedelta
        future_date = (datetime.now() + timedelta(days=10)).strftime("%Y-%m-%d")
        future_datetime = (datetime.now() + timedelta(days=10, hours=9)).strftime("%Y-%m-%d %H:%M:%S")

        booking_data = {
            "venue_id": venue_id,
            "how_long": 2,
            "date": future_date,
            "name_event": "Test Event",
            "description": "Test",
            "entry_time": future_datetime,
            "per_seat_price": 10
        }

        booking_response = await user_b.client.post(f"{config.base_url}/book_venue", json=booking_data)
        if booking_response.status_code != 200:
            await user_a.close()
            await user_b.close()
            self.record_result("Booking Isolation - Cancel", False, "Failed to create booking")
            return False, "Failed to create booking"

        booking_id = booking_response.json()["booking_id"]

        # User A tries to cancel User B's booking
        response_a = await user_a.client.put(f"{config.base_url}/cancel_booking/{booking_id}")

        await user_a.close()
        await user_b.close()

        if response_a.status_code == 404:
            self.record_result("Booking Isolation - Cancel", True, "User A cannot cancel User B's booking")
            return True, "User A cannot cancel User B's booking"
        else:
            self.record_result("Booking Isolation - Cancel", False, f"Expected 404, got {response_a.status_code}")
            return False, f"Expected 404, got {response_a.status_code}"
    
    async def run_all_tests(self) -> List[Dict]:
        """Run all security tests"""
        print("Running Security Tests...")
        
        tests = [
            self.test_user_cannot_access_other_user_venues(),
            self.test_user_cannot_modify_other_user_venue(),
            self.test_unauthenticated_user_rejected(),
            self.test_invalid_token_rejected(),
            self.test_expired_token_rejected(),
            self.test_sql_injection_attempt(),
            self.test_cross_user_venue_access_by_id(),
            self.test_unauthenticated_booking_rejected(),
            self.test_user_cannot_view_other_user_bookings(),
            self.test_user_cannot_cancel_other_user_booking(),
        ]
        
        results = await asyncio.gather(*tests)
        
        return self.results
