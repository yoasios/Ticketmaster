"""
Environment variable validation and configuration.
Fails fast at startup if required variables are missing or invalid.
"""
import os
from typing import Optional
from pydantic import BaseSettings, Field, validator


class Settings(BaseSettings):
    """Application settings with validation."""
    
    # Database
    DATABASE_URL: str = Field(
        default="sqlite:///./ticketmaster.db",
        description="Database connection URL"
    )
    
    # Redis
    REDIS_HOST: str = Field(
        default="localhost",
        description="Redis host address"
    )
    REDIS_PORT: int = Field(
        default=6379,
        description="Redis port"
    )
    REDIS_DB: int = Field(
        default=0,
        description="Redis database number"
    )
    
    # JWT/Security
    SECRET_KEY: str = Field(
        default="your-secret-key-change-in-production",
        description="Secret key for JWT token signing"
    )
    ALGORITHM: str = Field(
        default="HS256",
        description="JWT algorithm"
    )
    COOKIE_NAME: str = Field(
        default="auth_token",
        description="Name of the authentication cookie"
    )
    
    # Application
    APP_NAME: str = Field(
        default="Ticketmaster",
        description="Application name"
    )
    DEBUG: bool = Field(
        default=False,
        description="Debug mode"
    )
    
    # CORS
    ALLOWED_ORIGINS: str = Field(
        default="*",
        description="Comma-separated list of allowed CORS origins"
    )
    
    @validator("DATABASE_URL")
    def validate_database_url(cls, v):
        """Ensure database URL is not empty."""
        if not v or not v.strip():
            raise ValueError("DATABASE_URL cannot be empty")
        return v
    
    @validator("REDIS_PORT")
    def validate_redis_port(cls, v):
        """Ensure Redis port is valid."""
        if not 1 <= v <= 65535:
            raise ValueError("REDIS_PORT must be between 1 and 65535")
        return v
    
    @validator("SECRET_KEY")
    def validate_secret_key(cls, v):
        """Warn if using default secret key in production."""
        if v == "your-secret-key-change-in-production":
            import logging
            logging.warning("⚠️  Using default SECRET_KEY. Change this in production!")
        return v
    
    class Config:
        env_file = ".env"
        case_sensitive = True


# Global settings instance
settings = Settings()


def validate_startup():
    """
    Validate all critical settings at startup.
    Raises an exception if any critical check fails.
    """
    import logging
    logger = logging.getLogger(__name__)
    
    logger.info("Validating application configuration...")
    
    # Check database URL
    if not settings.DATABASE_URL:
        raise ValueError("DATABASE_URL is required")
    
    # Check Redis configuration
    if not settings.REDIS_HOST:
        raise ValueError("REDIS_HOST is required")
    
    # Warn about debug mode in production
    if settings.DEBUG:
        logger.warning("⚠️  DEBUG mode is enabled. Disable in production!")
    
    logger.info("✓ Configuration validated successfully")
    
    return True
