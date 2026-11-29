from fastapi import FastAPI, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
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
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI()

# CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

Base.metadata.create_all(bind=engine)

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

@app.on_event("startup")
def startup_event():
    """Initialize Redis cache on startup"""
    cache.connect()
    logger.info("Application startup complete")

@app.on_event("shutdown")
def shutdown_event():
    """Close Redis connection on shutdown"""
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

