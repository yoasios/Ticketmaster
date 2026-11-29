"""
Test Data Generation
"""
import random
import string
from typing import List, Dict
from datetime import datetime, timedelta

VALID_CATEGORIES = [
    "Music & Concerts",
    "Comedy & Entertainment",
    "Knowledge & Learning",
    "Business & Networking",
    "Social & Cultural Events",
    "Others"
]


class TestDataGenerator:
    """Generate realistic test data for Ticketmaster"""
    
    @staticmethod
    def generate_venue_name() -> str:
        """Generate a realistic venue name"""
        prefixes = ["Grand", "Royal", "City", "Central", "Metro", "Downtown", "Premier", "Elite"]
        types = ["Hall", "Center", "Arena", "Theater", "Auditorium", "Pavilion", "Club", "Lounge"]
        suffixes = ["Complex", "Plaza", "Square", "Gardens", "Park", "Tower"]
        
        return f"{random.choice(prefixes)} {random.choice(types)} {random.choice(suffixes) if random.random() > 0.5 else ''}".strip()
    
    @staticmethod
    def generate_description() -> str:
        """Generate a realistic venue description"""
        templates = [
            "A spacious venue perfect for hosting events and gatherings.",
            "Modern facility with state-of-the-art equipment and excellent acoustics.",
            "Premium event space ideal for corporate functions and private celebrations.",
            "Versatile venue suitable for various types of events and occasions.",
            "Elegant space with excellent amenities and professional staff."
        ]
        return random.choice(templates)
    
    @staticmethod
    def generate_location() -> str:
        """Generate a realistic location"""
        streets = ["Main Street", "Broadway", "Oak Avenue", "Park Road", "High Street", "Church Lane"]
        numbers = random.randint(100, 9999)
        cities = ["New York", "Los Angeles", "Chicago", "Houston", "Phoenix", "Philadelphia"]
        return f"{numbers} {random.choice(streets)}, {random.choice(cities)}"
    
    @staticmethod
    def generate_price_per_hour() -> int:
        """Generate a realistic price per hour"""
        return random.randint(50, 500)
    
    @staticmethod
    def generate_category() -> str:
        """Generate a valid category"""
        return random.choice(VALID_CATEGORIES)
    
    @staticmethod
    def generate_status() -> str:
        """Generate a status (always active for booking tests)"""
        return "active"
    
    @classmethod
    def generate_venue_data(cls, user_id: int) -> Dict:
        """Generate complete venue data"""
        max_capacity = random.randint(20, 200)
        # Determine if venue has seat breakdown (large venues)
        has_breakdown = max_capacity >= 55

        data = {
            "name": cls.generate_venue_name(),
            "description": cls.generate_description(),
            "location": cls.generate_location(),
            "price_per_hour": cls.generate_price_per_hour(),
            "category": cls.generate_category(),
            "status": cls.generate_status(),
            "max_capacity": max_capacity
        }

        if has_breakdown:
            # Generate seat breakdown that sums to max_capacity
            front = random.randint(10, max_capacity // 3)
            middle = random.randint(10, (max_capacity - front) // 2)
            back = max_capacity - front - middle
            data["front_seats"] = front
            data["middle_seats"] = middle
            data["back_seats"] = back
        else:
            # Small venue - no breakdown
            data["front_seats"] = None
            data["middle_seats"] = None
            data["back_seats"] = None

        return data
    
    @classmethod
    def generate_venues_batch(cls, count: int, user_id: int) -> List[Dict]:
        """Generate multiple venue data sets"""
        return [cls.generate_venue_data(user_id) for _ in range(count)]
    
    @staticmethod
    def generate_invalid_venue_data() -> Dict:
        """Generate invalid venue data for negative testing"""
        return {
            "name": "",  # Empty name
            "description": "",  # Empty description
            "location": "",  # Empty location
            "price_per_hour": -50,  # Negative price
            "category": "Invalid Category",  # Invalid category
            "status": "invalid_status"  # Invalid status
        }
