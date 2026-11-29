"""
Test Configuration
"""
import os
from dotenv import load_dotenv
from dataclasses import dataclass
from typing import Optional

# Load environment variables
load_dotenv()

@dataclass
class TestConfig:
    """Configuration for test execution"""
    base_url: str = "http://127.0.0.1:8000"
    test_timeout: int = 30
    request_timeout: int = 10
    max_concurrent_users: int = 50
    cleanup_after_test: bool = True
    test_database_path: Optional[str] = None
    
    # Authentication
    secret_key: str = "your-secret-key"
    cookie_name: str = "auth_token"
    
    # Load profiles
    baseline_users: int = 5
    normal_load_users: int = 20
    heavy_load_users: int = 50
    stress_test_users: int = 100
    spike_test_users: int = 200
    
    # Concurrency settings
    max_concurrent_requests: int = 100
    connection_pool_size: int = 20
    
    # Test data settings
    users_to_create: int = 10
    venues_per_user: int = 3

# Get configuration from environment or use defaults
config = TestConfig(
    base_url=os.getenv("TEST_BASE_URL", "http://127.0.0.1:8000"),
    test_timeout=int(os.getenv("TEST_TIMEOUT", "30")),
    request_timeout=int(os.getenv("REQUEST_TIMEOUT", "10")),
    max_concurrent_users=int(os.getenv("MAX_CONCURRENT_USERS", "50")),
    cleanup_after_test=os.getenv("CLEANUP_AFTER_TEST", "true").lower() == "true",
    test_database_path=os.getenv("TEST_DATABASE_PATH"),
    secret_key=os.getenv("SECRET_KEY", "your-secret-key"),
    cookie_name=os.getenv("COOKIE_NAME", "auth_token"),
)
