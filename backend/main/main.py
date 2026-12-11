from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from fastapi.middleware.trustedhost import TrustedHostMiddleware
from starlette.middleware.base import BaseHTTPMiddleware
import os
from backend.routes.health_check import router as health_check_router
from backend.routes.signin import router as signin_router
from backend.routes.login import router as login_router
from backend.routes.protected import router as protected_router
from backend.routes.logout import router as logout_router
from backend.utility.database import Base, engine, ensure_columns
from backend.models.user_data import User
from backend.models.venues_data import venues
from backend.models.book_venue import book_venue
from backend.models.participate_in_event import SeatBooking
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
from backend.routes.explore_events import router as explore_events_router
from backend.routes.refresh_db import router as refresh_db_router
from backend.routes.book_seat import router as book_seat_router
from backend.routes.get_event_seats import router as get_event_seats_router
from backend.routes.get_my_seat_bookings import router as get_my_seat_bookings_router
from backend.routes.cancel_seat_booking import router as cancel_seat_booking_router
from backend.routes.update_event import router as update_event_router
from backend.routes.replace_seat import router as replace_seat_router
from backend.routes.ws_notifications import router as ws_notifications_router
from backend.routes.past_notifications import router as past_notifications_router
from backend.notifications import manager as notification_manager
from backend.redis.redis_client import cache
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI()


class SecurityHeadersMiddleware(BaseHTTPMiddleware):
     async def dispatch(self, request, call_next):
         response = await call_next(request)
         response.headers["X-Content-Type-Options"] = "nosniff"
         response.headers["X-Frame-Options"] = "DENY"
         response.headers["X-XSS-Protection"] = "1; mode=block"
         response.headers["Strict-Transport-Security"] = "max-age=31536000; includeSubDomains"
         response.headers["Content-Security-Policy"] = "default-src 'self'; script-src 'self' 'unsafe-inline' 'unsafe-eval'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self' https://fonts.googleapis.com https://fonts.gstatic.com; connect-src 'self' https://fonts.googleapis.com https://fonts.gstatic.com; frame-ancestors 'none';"
         response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
         response.headers["Permissions-Policy"] = "geolocation=(), microphone=(), camera=()"
         return response

app.add_middleware(SecurityHeadersMiddleware)

# CORS middleware - restrict to localhost only for development
app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://127.0.0.1:8000", "http://localhost:8000"],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Content-Type"],
)

Base.metadata.create_all(bind=engine)
ensure_columns()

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
app.include_router(explore_events_router)
app.include_router(refresh_db_router)
app.include_router(book_seat_router)
app.include_router(get_event_seats_router)
app.include_router(get_my_seat_bookings_router)
app.include_router(cancel_seat_booking_router)
app.include_router(update_event_router)
app.include_router(replace_seat_router)
app.include_router(ws_notifications_router)
app.include_router(past_notifications_router)

@app.on_event("startup")
async def startup_event():
    """Initialize Redis cache and notification pub/sub on startup"""
    cache.connect()
    await notification_manager.start()
    logger.info("Application startup complete")

@app.on_event("shutdown")
async def shutdown_event():
    """Close Redis connection and notification listener on shutdown"""
    await notification_manager.stop()
    cache.close()
    logger.info("Application shutdown complete")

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

