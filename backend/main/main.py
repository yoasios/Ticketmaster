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
from backend.models.events import Event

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

# Root route - redirect to signin or dashboard based on auth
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
                    window.location.href = '/static/dashboard.html';
                } else {
                    window.location.href = '/static/signin.html';
                }
            } catch (error) {
                window.location.href = '/static/signin.html';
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

