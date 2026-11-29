from fastapi import APIRouter, HTTPException
from sqlalchemy import text
from backend.utility.database import SessionLocal
from backend.redis.redis_client import cache
import logging

logger = logging.getLogger(__name__)

router = APIRouter()

@router.get("/health")
def health_check():
    """
    Basic health check - returns OK if server is running.
    """
    return {"status": "ok", "service": "ticketmaster"}


@router.get("/health/detailed")
def detailed_health_check():
    """
    Detailed health check that validates database and Redis connections.
    Use this for load balancer health checks and monitoring.
    """
    health_status = {
        "status": "healthy",
        "service": "ticketmaster",
        "checks": {}
    }
    
    # Check database connection
    try:
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        db.close()
        health_status["checks"]["database"] = {"status": "ok", "message": "Database connection successful"}
    except Exception as e:
        health_status["checks"]["database"] = {"status": "error", "message": str(e)}
        health_status["status"] = "unhealthy"
        logger.error(f"Database health check failed: {e}")
    
    # Check Redis connection
    try:
        cache.client.ping()
        health_status["checks"]["redis"] = {"status": "ok", "message": "Redis connection successful"}
    except Exception as e:
        health_status["checks"]["redis"] = {"status": "error", "message": str(e)}
        health_status["status"] = "degraded" if health_status["status"] == "healthy" else "unhealthy"
        logger.error(f"Redis health check failed: {e}")
    
    # Return appropriate HTTP status
    if health_status["status"] == "unhealthy":
        raise HTTPException(status_code=503, detail=health_status)
    
    return health_status
