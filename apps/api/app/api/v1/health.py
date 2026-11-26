from fastapi import APIRouter
from datetime import datetime, timezone
import os, platform, socket

router = APIRouter()

@router.get("/health", tags=["health"])
async def health_check():
    return {
        "status": "ok",
        "service": "tantara-api",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": os.getenv("APP_VERSION", "1.0.0"),
        "environment": os.getenv("ENVIRONMENT", "dev"),
        "hostname": socket.gethostname(),
        "python": platform.python_version()
    }
