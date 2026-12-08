import re
from html import escape
from typing import Any

class InputSanitizer:
    """Sanitize user inputs to prevent XSS attacks"""

    @staticmethod
    def sanitize_string(value: str) -> str:
        """Sanitize string input by escaping HTML entities"""
        if not value:
            return ""
        return escape(str(value))

    @staticmethod
    def sanitize_email(email: str) -> str:
        """Validate and sanitize email"""
        if not email:
            return ""
        email = email.strip().lower()
        # Basic email validation
        if not re.match(r'^[a-zA-Z0-9._%+-]+@[a-zA-Z0-9.-]+\.[a-zA-Z]{2,}$', email):
            raise ValueError("Invalid email format")
        return email

    @staticmethod
    def sanitize_number(value: Any, min_val: int = None, max_val: int = None) -> int:
        """Validate and sanitize numeric input"""
        try:
            num = int(value)
            if min_val is not None and num < min_val:
                raise ValueError(f"Value must be at least {min_val}")
            if max_val is not None and num > max_val:
                raise ValueError(f"Value must be at most {max_val}")
            return num
        except (ValueError, TypeError):
            raise ValueError("Invalid number format")

    @staticmethod
    def sanitize_text(text: str, max_length: int = 1000) -> str:
        """Sanitize text input with length limit"""
        if not text:
            return ""
        text = escape(str(text).strip())
        if len(text) > max_length:
            raise ValueError(f"Text exceeds maximum length of {max_length}")
        return text

    @staticmethod
    def sanitize_venue_name(name: str) -> str:
        """Sanitize venue name"""
        return InputSanitizer.sanitize_text(name, max_length=200)

    @staticmethod
    def sanitize_event_name(name: str) -> str:
        """Sanitize event name"""
        return InputSanitizer.sanitize_text(name, max_length=200)

    @staticmethod
    def sanitize_description(desc: str) -> str:
        """Sanitize description"""
        return InputSanitizer.sanitize_text(desc, max_length=2000)

sanitizer = InputSanitizer()
