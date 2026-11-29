"""
Graceful shutdown handler to prevent data corruption during deployments.
Ensures all connections are closed properly before termination.
"""
import signal
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from backend.utility.database import engine
from backend.redis.redis_client import cache

logger = logging.getLogger(__name__)


class GracefulShutdown:
    """Manages graceful shutdown of the application."""
    
    def __init__(self):
        self.shutdown_requested = False
    
    def signal_handler(self, signum, frame):
        """Handle shutdown signals (SIGTERM, SIGINT)."""
        logger.info(f"Received signal {signum}, initiating graceful shutdown...")
        self.shutdown_requested = True
    
    def setup_signal_handlers(self):
        """Register signal handlers for graceful shutdown."""
        signal.signal(signal.SIGTERM, self.signal_handler)
        signal.signal(signal.SIGINT, self.signal_handler)
        logger.info("Signal handlers registered for graceful shutdown")


shutdown_manager = GracefulShutdown()


@asynccontextmanager
async def lifespan(app: FastAPI):
    """
    Lifespan context manager for startup and shutdown events.
    Replaces the deprecated @app.on_event decorators.
    """
    # Startup
    logger.info("=" * 60)
    logger.info("Starting application...")
    logger.info("=" * 60)
    
    # Setup signal handlers
    shutdown_manager.setup_signal_handlers()
    
    # Connect to Redis
    try:
        cache.connect()
        logger.info("✓ Redis connected")
    except Exception as e:
        logger.error(f"✗ Failed to connect to Redis: {e}")
        raise
    
    # Validate database connection
    try:
        from backend.utility.database import SessionLocal
        db = SessionLocal()
        db.execute("SELECT 1")
        db.close()
        logger.info("✓ Database connection validated")
    except Exception as e:
        logger.error(f"✗ Failed to connect to database: {e}")
        raise
    
    logger.info("✓ Application startup complete")
    
    # Yield control to the application
    yield
    
    # Shutdown
    logger.info("=" * 60)
    logger.info("Shutting down application...")
    logger.info("=" * 60)
    
    # Close Redis connection
    try:
        cache.close()
        logger.info("✓ Redis connection closed")
    except Exception as e:
        logger.error(f"✗ Error closing Redis: {e}")
    
    # Close database connections
    try:
        engine.dispose()
        logger.info("✓ Database connections closed")
    except Exception as e:
        logger.error(f"✗ Error closing database: {e}")
    
    logger.info("✓ Application shutdown complete")
