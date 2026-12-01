import time
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_session

router = APIRouter()
START_TIME = time.time()
VERSION = "1.0.0"

@router.get("/health", tags=["système"], summary="Vérifie que l'API et la base répondent")
async def health(session: AsyncSession = Depends(get_session)):
    start = time.time()
    try:
        await session.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(status_code=503, detail={"status": "error", "database": "down"}) from exc

    db_latency_ms = round((time.time() - start) * 1000, 2)
    uptime_s = round(time.time() - START_TIME, 1)

    return {
        "status": "ok",
        "database": "up",
        "db_latency_ms": db_latency_ms,
        "uptime_seconds": uptime_s,
        "version": VERSION,
        "timestamp": datetime.now(timezone.utc).isoformat(),
    }
