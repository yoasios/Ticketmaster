from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.exceptions import RequestValidationError
from starlette.exceptions import HTTPException as StarletteHTTPException
import os
from backend.routes.health_check import router as health_check_router
from backend.routes.signin import router as signin_router
from backend.routes.login import router as login_router
from backend.routes.protected import router as protected_router
from backend.routes.logout import router as logout_router
from backend.utility.database import Base, engine
from backend.models.user_data import User
from backend.models.venues_data import venues
from backend.models.book_venue import book_venue
from backend.routes.add_venues import router as add_venues_router
from backend.routes.view_your_venues import router as view_your_venues_router
from backend.routes.explore_venues import router as explore_venues_router
from backend.routes.update_your_venues import router as update_your_venues_router
from backend.routes.search_venues import router as search_venues_router
from backend.routes.book_venue import router as book_venue_router
from backend.routes.my_bookings import router as my_bookings_router
from backend.routes.venue_bookings import router as venue_bookings_router
from backend.routes.cancel_booking import router as cancel_booking_router
from backend.routes.get_venue import router as get_venue_router
from backend.redis.redis_client import cache
from backend.utility.logging_config import setup_logging
from backend.utility.config import validate_startup
from backend.middleware.error_handler import (
    global_exception_handler,
    validation_exception_handler,
    http_exception_handler
)
from backend.middleware.request_logging import RequestLoggingMiddleware
from backend.middleware.shutdown import lifespan
import logging

# Setup production logging first
setup_logging()
logger = logging.getLogger(__name__)

# Validate configuration at startup
validate_startup()

# Create FastAPI app with lifespan manager
app = FastAPI(lifespan=lifespan)

# Add request logging middleware (first to capture all requests)
app.add_middleware(RequestLoggingMiddleware)

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register global exception handlers
app.add_exception_handler(Exception, global_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(StarletteHTTPException, http_exception_handler)

# Create database tables
Base.metadata.create_all(bind=engine)

# Include all routers
app.include_router(health_check_router)
app.include_router(signin_router)
app.include_router(login_router)
app.include_router(protected_router)
app.include_router(logout_router)
app.include_router(add_venues_router)
app.include_router(view_your_venues_router)
app.include_router(explore_venues_router)
app.include_router(update_your_venues_router)
app.include_router(search_venues_router)
app.include_router(book_venue_router)
app.include_router(my_bookings_router)
app.include_router(venue_bookings_router)
app.include_router(cancel_booking_router)
app.include_router(get_venue_router)

# Root route - redirect to index (main entry point for browsing)
@app.get("/")
def root():
    return Response(
        """
        <script>
        async function checkAuth() {
            try {
                const response = await fetch('/protected', {
                    method: 'GET',
                    credentials: 'include'
                });
                if (response.ok) {
                    window.location.href = '/static/index.html';
                } else {
                    window.location.href = '/static/login.html';
                }
            } catch (error) {
                window.location.href = '/static/login.html';
            }
        }
        checkAuth();
        </script>
        """,
        media_type="text/html"
    )

# Serve static files
frontend_path = os.path.abspath(os.path.join(os.path.dirname(__file__), "../../frontend"))
app.mount("/static", StaticFiles(directory=frontend_path), name="static")

