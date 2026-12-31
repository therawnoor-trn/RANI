"""Process liveness and dependency readiness endpoints."""
import os
from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from sqlalchemy import select
from sqlalchemy.exc import SQLAlchemyError

from app.db.session import SessionLocal, engine
from app.models.worker_heartbeat import WorkerHeartbeat

router = APIRouter()


@router.get("/health")
def health():
    """Liveness only: confirms the API process can answer HTTP requests."""
    return {"status": "ok", "service": "rani-api"}


@router.get("/ready")
def readiness():
    """Readiness: require a working database connection before traffic is sent."""
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))
    except SQLAlchemyError:
        # Do not expose connection strings, hostnames, or driver error details.
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"status": "not_ready", "dependency": "database"},
        ) from None
    return {"status": "ready", "service": "rani-api", "checks": {"database": "ok"}}


@router.get("/ready/worker")
def worker_readiness():
    """Worker probe: require a recent webhook-worker heartbeat and a non-failed cycle."""
    try:
        max_age = max(5, int(os.getenv("RANI_WORKER_HEARTBEAT_MAX_AGE_SECONDS", "30")))
    except ValueError:
        max_age = 30
    db = SessionLocal()
    try:
        heartbeat = db.scalars(
            select(WorkerHeartbeat)
            .where(WorkerHeartbeat.service_name == "webhook-worker")
            .order_by(WorkerHeartbeat.last_seen_at.desc())
            .limit(1)
        ).first()
        if heartbeat is None:
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={"status": "not_ready", "dependency": "webhook_worker", "reason": "heartbeat_missing"},
            )
        seen = heartbeat.last_seen_at
        if seen.tzinfo is None:
            seen = seen.replace(tzinfo=timezone.utc)
        age = max(0.0, (datetime.now(timezone.utc) - seen).total_seconds())
        cycle_status = (heartbeat.metadata_json or {}).get("last_cycle_status", "unknown")
        if age > max_age or cycle_status == "failed":
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail={"status": "not_ready", "dependency": "webhook_worker",
                        "reason": "stale_heartbeat" if age > max_age else "cycle_failed"},
            )
        return {"status": "ready", "service": "rani-webhook-worker",
                "checks": {"heartbeat": "recent", "last_cycle": cycle_status}}
    except SQLAlchemyError:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail={"status": "not_ready", "dependency": "database"},
        ) from None
    finally:
        db.close()
