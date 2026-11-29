"""
Authentication and Session Management
"""
import httpx
from typing import Optional, Dict
from tests.simulated_user import SimulatedUser
from tests.config import config


class AuthenticationManager:
    """Handle authentication for simulated users"""
    
    def __init__(self, base_url: str = config.base_url):
        self.base_url = base_url
    
    async def register_user(self, user: SimulatedUser) -> bool:
        """Register a new user"""
        try:
            async with httpx.AsyncClient(timeout=config.request_timeout) as client:
                response = await client.post(
                    f"{self.base_url}/signin",
                    json={
                        "username": user.username,
                        "email": user.email,
                        "hash_password": user.password
                    }
                )
                
                if response.status_code == 200:
                    # Extract auth token from set-cookie header
                    user.auth_token = None
                    if "set-cookie" in response.headers:
                        cookie_header = response.headers["set-cookie"]
                        # Parse the auth_token value using the actual cookie name
                        for part in cookie_header.split(";"):
                            part = part.strip()
                            if part.startswith(f"{config.cookie_name}="):
                                user.auth_token = part.split("=", 1)[1]
                                break
                    
                    if user.auth_token:
                        # Create a new client with the cookie
                        user.client = httpx.AsyncClient(
                            timeout=config.request_timeout,
                            cookies={config.cookie_name: user.auth_token}
                        )
                        user.record_success()
                        return True
                    else:
                        user.record_failure("Failed to extract auth token from response")
                        return False
                else:
                    user.record_failure(
                        f"Registration failed: {response.text}",
                        response.status_code
                    )
                    return False
        except Exception as e:
            user.record_failure(f"Registration error: {str(e)}")
            return False
    
    async def login_user(self, user: SimulatedUser) -> bool:
        """Login an existing user"""
        try:
            async with httpx.AsyncClient(timeout=config.request_timeout) as client:
                response = await client.post(
                    f"{self.base_url}/login",
                    json={
                        "email": user.email,
                        "hash_password": user.password
                    }
                )
                
                if response.status_code == 200:
                    # Extract auth token from set-cookie header
                    user.auth_token = None
                    if "set-cookie" in response.headers:
                        cookie_header = response.headers["set-cookie"]
                        # Parse the auth_token value using the actual cookie name
                        for part in cookie_header.split(";"):
                            part = part.strip()
                            if part.startswith(f"{config.cookie_name}="):
                                user.auth_token = part.split("=", 1)[1]
                                break
                    
                    if user.auth_token:
                        # Create a new client with the cookie
                        user.client = httpx.AsyncClient(
                            timeout=config.request_timeout,
                            cookies={config.cookie_name: user.auth_token}
                        )
                        user.record_success()
                        return True
                    else:
                        user.record_failure("Failed to extract auth token from response")
                        return False
                else:
                    user.record_failure(
                        f"Login failed: {response.text}",
                        response.status_code
                    )
                    return False
        except Exception as e:
            user.record_failure(f"Login error: {str(e)}")
            return False
    
    async def logout_user(self, user: SimulatedUser) -> bool:
        """Logout a user"""
        try:
            response = await user.client.post(f"{self.base_url}/logout")
            if response.status_code == 200:
                user.auth_token = None
                user.client = httpx.AsyncClient(timeout=config.request_timeout)
                user.record_success()
                return True
            else:
                user.record_failure(
                    f"Logout failed: {response.text}",
                    response.status_code
                )
                return False
        except Exception as e:
            user.record_failure(f"Logout error: {str(e)}")
            return False
    
    async def verify_authentication(self, user: SimulatedUser) -> bool:
        """Verify user is authenticated by calling protected endpoint"""
        try:
            response = await user.client.get(f"{self.base_url}/protected")
            if response.status_code == 200:
                user.record_success()
                return True
            else:
                user.record_failure(
                    f"Authentication verification failed: {response.text}",
                    response.status_code
                )
                return False
        except Exception as e:
            user.record_failure(f"Authentication verification error: {str(e)}")
            return False
