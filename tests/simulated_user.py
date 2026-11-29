"""
Simulated User for Testing
"""
import asyncio
import httpx
from typing import Dict, List, Optional
from dataclasses import dataclass, field
from datetime import datetime
import random
import string
from tests.config import config


@dataclass
class SimulatedUser:
    """Represents a simulated user with independent state"""
    user_id: str
    username: str
    email: str
    password: str
    role: str = "user"
    
    # Authentication state
    auth_token: Optional[str] = None
    
    # Created resources
    venue_ids: List[int] = field(default_factory=list)
    
    # Statistics
    requests_sent: int = 0
    requests_succeeded: int = 0
    requests_failed: int = 0
    errors: List[Dict] = field(default_factory=list)
    
    # HTTP client
    client: Optional[httpx.AsyncClient] = None
    
    def __post_init__(self):
        self.client = httpx.AsyncClient(
            timeout=10.0,
            cookies={config.cookie_name: self.auth_token} if self.auth_token else None
        )
    
    async def close(self):
        """Close HTTP client"""
        if self.client:
            await self.client.aclose()
    
    def record_success(self):
        """Record a successful request"""
        self.requests_sent += 1
        self.requests_succeeded += 1
    
    def record_failure(self, error: str, status_code: Optional[int] = None):
        """Record a failed request"""
        self.requests_sent += 1
        self.requests_failed += 1
        self.errors.append({
            "timestamp": datetime.utcnow().isoformat(),
            "error": error,
            "status_code": status_code
        })
    
    def get_stats(self) -> Dict:
        """Get user statistics"""
        return {
            "user_id": self.user_id,
            "username": self.username,
            "role": self.role,
            "requests_sent": self.requests_sent,
            "requests_succeeded": self.requests_succeeded,
            "requests_failed": self.requests_failed,
            "success_rate": (self.requests_succeeded / self.requests_sent * 100) if self.requests_sent > 0 else 0,
            "venue_count": len(self.venue_ids),
            "error_count": len(self.errors)
        }


class UserFactory:
    """Factory for creating simulated users"""
    
    @staticmethod
    def generate_username() -> str:
        """Generate a random username"""
        return f"testuser_{''.join(random.choices(string.ascii_lowercase, k=8))}"
    
    @staticmethod
    def generate_email(username: str) -> str:
        """Generate a random email"""
        return f"{username}@test.example.com"
    
    @staticmethod
    def generate_password() -> str:
        """Generate a random password"""
        return ''.join(random.choices(string.ascii_letters + string.digits, k=12))
    
    @classmethod
    def create_user(cls, user_id: str, role: str = "user") -> SimulatedUser:
        """Create a new simulated user"""
        username = cls.generate_username()
        email = cls.generate_email(username)
        password = cls.generate_password()
        
        return SimulatedUser(
            user_id=user_id,
            username=username,
            email=email,
            password=password,
            role=role
        )
    
    @classmethod
    def create_users(cls, count: int, role: str = "user") -> List[SimulatedUser]:
        """Create multiple simulated users"""
        return [cls.create_user(f"user_{i}", role) for i in range(count)]
