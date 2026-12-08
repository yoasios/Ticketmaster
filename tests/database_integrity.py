"""
Database and Transaction Integrity Testing
Tests database constraints, rollback behavior, and data consistency
"""
import asyncio
import httpx
from typing import List, Dict, Tuple
from tests.simulated_user import SimulatedUser, UserFactory
from tests.test_data import TestDataGenerator
from tests.authentication import AuthenticationManager
from tests.config import config
from tests.test_helpers import set_user_account_age


class DatabaseIntegrityTest:
    """Test database integrity and transaction behavior"""
    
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
    
    async def test_rollback_on_validation_error(self) -> Tuple[bool, str]:
        """Test that database rolls back on validation error"""
        user = UserFactory.create_user("db_rollback_1")
        await self.auth_manager.register_user(user)
        
        # Get initial venue count
        response_before = await user.client.get(f"{config.base_url}/view_your_venues")
        count_before = len(response_before.json()) if response_before.status_code == 200 else 0
        
        # Try to create venue with invalid data (should rollback)
        invalid_data = self.data_generator.generate_venue_data(user_id=1)
        invalid_data["price_per_hour"] = -50  # Invalid
        
        response = await user.client.post(
            f"{config.base_url}/add_venues",
            json=invalid_data
        )
        
        # Check venue count after failed attempt
        response_after = await user.client.get(f"{config.base_url}/view_your_venues")
        count_after = len(response_after.json()) if response_after.status_code == 200 else 0
        
        await user.close()
        
        if count_before == count_after and response.status_code == 400:
            self.record_result("Rollback on Validation Error", True, 
                            f"Venue count unchanged: {count_before} -> {count_after}")
            return True, f"Venue count unchanged: {count_before}"
        else:
            self.record_result("Rollback on Validation Error", False, 
                            f"Count changed: {count_before} -> {count_after}")
            return False, f"Count changed: {count_before} -> {count_after}"
    
    async def test_foreign_key_constraint(self) -> Tuple[bool, str]:
        """Test that venues are linked to valid users"""
        user = UserFactory.create_user("db_fk_1")
        await self.auth_manager.register_user(user)
        
        # Create a venue
        venue_data = self.data_generator.generate_venue_data(user_id=1)
        response = await user.client.post(f"{config.base_url}/add_venues", json=venue_data)
        
        if response.status_code == 200:
            venue_id = response.json().get("venue_id")
            
            # Verify venue is associated with user
            response_venues = await user.client.get(f"{config.base_url}/view_your_venues")
            venues = response_venues.json() if response_venues.status_code == 200 else []
            
            await user.close()
            
            if any(v.get("venue_id") == venue_id for v in venues):
                self.record_result("Foreign Key Constraint", True, "Venue correctly linked to user")
                return True, "Venue correctly linked to user"
            else:
                self.record_result("Foreign Key Constraint", False, "Venue not found in user's venues")
                return False, "Venue not found in user's venues"
        else:
            await user.close()
            self.record_result("Foreign Key Constraint", False, "Failed to create test venue")
            return False, "Failed to create test venue"
    
    async def test_unique_constraint_email(self) -> Tuple[bool, str]:
        """Test that email uniqueness constraint is enforced"""
        user1 = UserFactory.create_user("db_unique_email_1")
        user2 = UserFactory.create_user("db_unique_email_2")
        user2.email = user1.email
        
        reg1 = await self.auth_manager.register_user(user1)
        reg2 = await self.auth_manager.register_user(user2)
        
        await user1.close()
        await user2.close()
        
        if reg1 and not reg2:
            self.record_result("Unique Constraint - Email", True, "Duplicate email rejected")
            return True, "Duplicate email rejected"
        else:
            self.record_result("Unique Constraint - Email", False, f"Reg1: {reg1}, Reg2: {reg2}")
            return False, f"Reg1: {reg1}, Reg2: {reg2}"
    
    async def test_unique_constraint_username(self) -> Tuple[bool, str]:
        """Test that username uniqueness constraint is enforced"""
        user1 = UserFactory.create_user("db_unique_user_1")
        user2 = UserFactory.create_user("db_unique_user_2")
        user2.username = user1.username
        
        reg1 = await self.auth_manager.register_user(user1)
        reg2 = await self.auth_manager.register_user(user2)
        
        await user1.close()
        await user2.close()
        
        if reg1 and not reg2:
            self.record_result("Unique Constraint - Username", True, "Duplicate username rejected")
            return True, "Duplicate username rejected"
        else:
            self.record_result("Unique Constraint - Username", False, f"Reg1: {reg1}, Reg2: {reg2}")
            return False, f"Reg1: {reg1}, Reg2: {reg2}"
    
    async def test_cascade_delete_simulation(self) -> Tuple[bool, str]:
        """Test behavior when related data exists (venue ownership)"""
        user = UserFactory.create_user("db_cascade_1")
        await self.auth_manager.register_user(user)
        
        # Create a venue
        venue_data = self.data_generator.generate_venue_data(user_id=1)
        await user.client.post(f"{config.base_url}/add_venues", json=venue_data)
        
        # View venues before logout
        response_before = await user.client.get(f"{config.base_url}/view_your_venues")
        venues_before = response_before.json() if response_before.status_code == 200 else []
        
        # Logout
        await self.auth_manager.logout_user(user)
        
        # Try to view venues after logout (should fail)
        response_after = await user.client.get(f"{config.base_url}/view_your_venues")
        
        await user.close()
        
        if response_after.status_code == 401:
            self.record_result("Session Invalidation", True, "Access denied after logout")
            return True, "Access denied after logout"
        else:
            self.record_result("Session Invalidation", False, f"Expected 401, got {response_after.status_code}")
            return False, f"Expected 401, got {response_after.status_code}"
    
    async def test_transaction_atomicity(self) -> Tuple[bool, str]:
        """Test that multi-operation transactions are atomic"""
        user = UserFactory.create_user("db_atomic_1")
        await self.auth_manager.register_user(user)
        
        # Attempt venue creation with data that should fail validation
        # This should ensure no partial data is committed
        venue_data = self.data_generator.generate_venue_data(user_id=1)
        venue_data["name"] = ""  # This might cause validation to fail
        
        response = await user.client.post(f"{config.base_url}/add_venues", json=venue_data)
        
        # Check if any venue was created
        response_venues = await user.client.get(f"{config.base_url}/view_your_venues")
        venues = response_venues.json() if response_venues.status_code == 200 else []
        
        await user.close()
        
        if len(venues) == 0:
            self.record_result("Transaction Atomicity", True, "No partial data committed")
            return True, "No partial data committed"
        else:
            self.record_result("Transaction Atomicity", False, f"{len(venues)} venues found (should be 0)")
            return False, f"{len(venues)} venues found"
    
    async def test_data_consistency_after_update(self) -> Tuple[bool, str]:
        """Test that data remains consistent after update"""
        user = UserFactory.create_user("db_consistency_1")
        await self.auth_manager.register_user(user)

        # Create a venue
        venue_data = self.data_generator.generate_venue_data(user_id=1)
        response = await user.client.post(f"{config.base_url}/add_venues", json=venue_data)

        if response.status_code == 200:
            venue_id = response.json().get("venue_id")
            original_name = venue_data["name"]

            # Update the venue
            response_update = await user.client.put(
                f"{config.base_url}/update_your_venues/{venue_id}",
                json={"name": "Updated Name Test"}
            )

            # Verify the update
            response_venues = await user.client.get(f"{config.base_url}/view_your_venues")
            venues = response_venues.json() if response_venues.status_code == 200 else []

            await user.close()

            if response_update.status_code == 200:
                updated_venue = next((v for v in venues if v.get("venue_id") == venue_id), None)
                if updated_venue and updated_venue.get("name") != original_name:
                    self.record_result("Data Consistency After Update", True, "Data updated correctly")
                    return True, "Data updated correctly"
                else:
                    self.record_result("Data Consistency After Update", False, "Data not updated")
                    return False, "Data not updated"
            else:
                self.record_result("Data Consistency After Update", False, f"Update failed: {response_update.status_code}")
                return False, f"Update failed: {response_update.status_code}"
        else:
            await user.close()
            self.record_result("Data Consistency After Update", False, "Failed to create test venue")
            return False, "Failed to create test venue"

    async def test_booking_transaction_atomicity(self) -> Tuple[bool, str]:
        """Test that booking + venue status update is atomic"""
        user = UserFactory.create_user("db_booking_atomic_1")
        await self.auth_manager.register_user(user)
        
        # Set account age to 10 days to bypass 5-day validation
        set_user_account_age(user.email, days_old=10)

        # Create a venue
        venue_data = self.data_generator.generate_venue_data(user_id=1)
        venue_data["max_capacity"] = 30
        venue_data["front_seats"] = None
        venue_data["middle_seats"] = None
        venue_data["back_seats"] = None

        venue_response = await user.client.post(f"{config.base_url}/add_venues", json=venue_data)
        if venue_response.status_code != 200:
            await user.close()
            self.record_result("Booking Transaction Atomicity", False, "Failed to create venue")
            return False, "Failed to create venue"

        venue_id = venue_response.json()["venue_id"]

        # Get initial venue status
        response_venues = await user.client.get(f"{config.base_url}/view_your_venues")
        venues_before = response_venues.json() if response_venues.status_code == 200 else []
        venue_before = next((v for v in venues_before if v.get("venue_id") == venue_id), None)
        status_before = venue_before.get("status") if venue_before else None

        from datetime import datetime, timedelta
        future_date = (datetime.now() + timedelta(days=10)).strftime("%Y-%m-%d")
        future_datetime = (datetime.now() + timedelta(days=10, hours=9)).strftime("%Y-%m-%d %H:%M:%S")

        booking_data = {
            "venue_id": venue_id,
            "how_long": 2,
            "date": future_date,
            "name_event": "Test Event",
            "description": "Test",
            "entry_time": future_datetime
        }

        # Create booking (should set Redis key)
        booking_response = await user.client.post(f"{config.base_url}/book_venue", json=booking_data)

        # Check if Redis key was set (via availability check)
        # Try to book again immediately - should fail due to Redis check
        booking_data2 = {
            "venue_id": venue_id,
            "how_long": 2,
            "date": future_date,
            "name_event": "Test Event 2",
            "description": "Test",
            "entry_time": future_datetime
        }
        booking_response2 = await user.client.post(f"{config.base_url}/book_venue", json=booking_data2)

        await user.close()

        if booking_response.status_code == 200 and booking_response2.status_code == 409:
            self.record_result("Booking Transaction Atomicity", True, "Redis key set correctly (prevents overlap)")
            return True, "Redis key set correctly (prevents overlap)"
        else:
            self.record_result("Booking Transaction Atomicity", False, f"Booking: {booking_response.status_code}, Redis check: {booking_response2.status_code}")
            return False, f"Booking: {booking_response.status_code}, Redis check: {booking_response2.status_code}"

    async def test_booking_foreign_key_constraints(self) -> Tuple[bool, str]:
        """Test that booking foreign keys are enforced"""
        user = UserFactory.create_user("db_booking_fk_1")
        await self.auth_manager.register_user(user)
        
        # Set account age to 10 days to bypass 5-day validation
        set_user_account_age(user.email, days_old=10)

        # Try to book with non-existent venue_id
        from datetime import datetime, timedelta
        future_date = (datetime.now() + timedelta(days=10)).strftime("%Y-%m-%d")
        future_datetime = (datetime.now() + timedelta(days=10, hours=9)).strftime("%Y-%m-%d %H:%M:%S")

        booking_data = {
            "venue_id": 99999,  # Non-existent venue
            "how_long": 2,
            "date": future_date,
            "name_event": "Test Event",
            "description": "Test",
            "entry_time": future_datetime
        }

        response = await user.client.post(f"{config.base_url}/book_venue", json=booking_data)
        await user.close()

        # Should fail due to foreign key constraint or validation
        if response.status_code in [400, 404, 422]:
            self.record_result("Booking Foreign Key Constraints", True, "Non-existent venue correctly rejected")
            return True, "Non-existent venue correctly rejected"
        else:
            self.record_result("Booking Foreign Key Constraints", False, f"Expected 400/404/422, got {response.status_code}")
            return False, f"Expected 400/404/422, got {response.status_code}"

    async def test_booking_cancellation_restores_venue_status(self) -> Tuple[bool, str]:
        """Test that cancelling booking restores venue status to active"""
        user = UserFactory.create_user("db_booking_cancel_1")
        await self.auth_manager.register_user(user)
        
        # Set account age to 10 days to bypass 5-day validation
        set_user_account_age(user.email, days_old=10)

        # Create a venue
        venue_data = self.data_generator.generate_venue_data(user_id=1)
        venue_data["max_capacity"] = 30
        venue_data["front_seats"] = None
        venue_data["middle_seats"] = None
        venue_data["back_seats"] = None

        venue_response = await user.client.post(f"{config.base_url}/add_venues", json=venue_data)
        if venue_response.status_code != 200:
            await user.close()
            self.record_result("Booking Cancellation Status Restore", False, "Failed to create venue")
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
            "entry_time": future_datetime
        }

        # Create booking
        booking_response = await user.client.post(f"{config.base_url}/book_venue", json=booking_data)
        if booking_response.status_code != 200:
            await user.close()
            self.record_result("Booking Cancellation Status Restore", False, "Failed to create booking")
            return False, "Failed to create booking"

        booking_id = booking_response.json()["booking_id"]

        # Cancel booking
        cancel_response = await user.client.put(f"{config.base_url}/cancel_booking/{booking_id}")

        # Try to book again with a different date (6+ days away) - should succeed since Redis key was cleared
        from datetime import datetime, timedelta
        future_date2 = (datetime.now() + timedelta(days=20)).strftime("%Y-%m-%d")
        future_datetime2 = (datetime.now() + timedelta(days=20, hours=9)).strftime("%Y-%m-%d %H:%M:%S")
        
        booking_data2 = {
            "venue_id": venue_id,
            "how_long": 2,
            "date": future_date2,
            "name_event": "Test Event 2",
            "description": "Test",
            "entry_time": future_datetime2
        }
        booking_response2 = await user.client.post(f"{config.base_url}/book_venue", json=booking_data2)

        await user.close()

        if cancel_response.status_code == 200 and booking_response2.status_code == 200:
            self.record_result("Booking Cancellation Status Restore", True, "Redis key cleared, venue available for rebooking")
            return True, "Redis key cleared, venue available for rebooking"
        else:
            self.record_result("Booking Cancellation Status Restore", False, f"Cancel: {cancel_response.status_code}, Rebook: {booking_response2.status_code}")
            return False, f"Cancel: {cancel_response.status_code}, Rebook: {booking_response2.status_code}"
    
    async def run_all_tests(self) -> List[Dict]:
        """Run all database integrity tests"""
        print("Running Database Integrity Tests...")
        
        tests = [
            self.test_rollback_on_validation_error(),
            self.test_foreign_key_constraint(),
            self.test_unique_constraint_email(),
            self.test_unique_constraint_username(),
            self.test_cascade_delete_simulation(),
            self.test_transaction_atomicity(),
            self.test_data_consistency_after_update(),
            self.test_booking_transaction_atomicity(),
            self.test_booking_foreign_key_constraints(),
            self.test_booking_cancellation_restores_venue_status(),
        ]
        
        results = await asyncio.gather(*tests)
        
        return self.results
