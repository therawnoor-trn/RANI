"""Long-running durable inbound webhook worker.

Run with ``python -m app.services.webhook_worker``. Heartbeats include bounded,
non-sensitive cycle telemetry so operators can distinguish a live process from
one that is alive but repeatedly failing its work loop.
"""
import logging
import os
import socket
import signal
import threading
from datetime import datetime, timedelta, timezone
from sqlalchemy import or_, select
from app.db.session import SessionLocal
from app.models.audit import InboundEvent
from app.models.worker_heartbeat import WorkerHeartbeat
from app.services.conversation_ingest import process_pending_events

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("rani.webhook_worker")


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)



def _rotate_workspace_ids(workspace_ids: list[str], after: str | None, limit: int = 1000) -> list[str]:
    """Return a deterministic round-robin slice after the last served workspace."""
    ordered = sorted(set(workspace_ids))
    if not ordered:
        return []
    if after in ordered:
        start = (ordered.index(after) + 1) % len(ordered)
        ordered = ordered[start:] + ordered[:start]
    elif after:
        # The previous workspace may have no queued work now. Continue at the
        # first lexical successor instead of restarting at the busiest prefix.
        successors = [item for item in ordered if item > after]
        if successors:
            ordered = successors + [item for item in ordered if item <= after]
    return ordered[:max(1, limit)]


def run_once(instance_id: str, db_factory=SessionLocal, batch_size: int = 100) -> int:
    """Run one poll cycle and persist safe operational telemetry."""
    db = db_factory()
    started = _utcnow()
    try:
        heartbeat = db.get(WorkerHeartbeat, instance_id)
        if heartbeat is None:
            heartbeat = WorkerHeartbeat(instance_id=instance_id, service_name="webhook-worker",
                last_seen_at=started, metadata_json={})
            db.add(heartbeat)
            db.flush()
        metadata = dict(heartbeat.metadata_json or {})
        metadata["last_cycle_started_at"] = started.isoformat()
        heartbeat.last_seen_at = started
        heartbeat.metadata_json = metadata
        db.commit()

        # Include expired processing leases as well as due pending events.
        # Otherwise a worker restart can strand an event forever in "processing".
        stale_before = started - timedelta(minutes=5)
        discovered_workspace_ids = db.scalars(select(InboundEvent.workspace_id).where(or_(
            (InboundEvent.processing_status == "pending") & (InboundEvent.available_at <= started),
            (InboundEvent.processing_status == "processing") & (InboundEvent.locked_at <= stale_before),
        )).distinct()).all()
        workspace_ids = _rotate_workspace_ids(
            discovered_workspace_ids, metadata.get("last_workspace_id"), limit=1000
        )
        total = 0
        workspace_failures = 0
        last_workspace_error_type = None
        last_workspace_id = metadata.get("last_workspace_id")
        for workspace_id in workspace_ids:
            last_workspace_id = workspace_id
            try:
                total += process_pending_events(db, workspace_id, max(1, min(batch_size, 500)))
            except Exception as exc:
                # A workspace-level failure must not starve unrelated workspaces.
                # Roll back the failed transaction before continuing with this session.
                db.rollback()
                workspace_failures += 1
                last_workspace_error_type = type(exc).__name__
                logger.exception("Webhook processing failed for one workspace")

        finished = _utcnow()
        metadata = dict(heartbeat.metadata_json or {})
        metadata.update({
            "last_cycle_finished_at": finished.isoformat(),
            "last_cycle_status": ("failed" if workspace_failures == len(workspace_ids) and workspace_failures else "degraded" if workspace_failures else "healthy"),
            "last_error_type": last_workspace_error_type,
            "workspace_failures": workspace_failures,
            "consecutive_failures": (int(metadata.get("consecutive_failures", 0)) + 1) if workspace_failures else 0,
            "total_processed": int(metadata.get("total_processed", 0)) + total,
            "last_processed_count": total,
            "last_workspace_id": last_workspace_id,
            "workspaces_visited": len(workspace_ids),
        })
        heartbeat.last_seen_at = finished
        heartbeat.metadata_json = metadata
        db.commit()
        if total:
            logger.info("Processed %s inbound events across %s workspaces", total, len(workspace_ids))
        return total
    except Exception as exc:
        logger.exception("Webhook worker cycle failed")
        try:
            db.rollback()
            heartbeat = db.get(WorkerHeartbeat, instance_id)
            if heartbeat is not None:
                metadata = dict(heartbeat.metadata_json or {})
                metadata.update({
                    "last_cycle_finished_at": _utcnow().isoformat(),
                    "last_cycle_status": "failed",
                    "last_error_type": type(exc).__name__,
                    "consecutive_failures": int(metadata.get("consecutive_failures", 0)) + 1,
                    "last_processed_count": 0,
                })
                heartbeat.last_seen_at = _utcnow()
                heartbeat.metadata_json = metadata
                db.commit()
        except Exception:
            logger.exception("Could not persist webhook worker failure telemetry")
            db.rollback()
        return 0
    finally:
        db.close()


def run(poll_seconds: float = 2.0, batch_size: int = 100, stop_event=None) -> None:
    """Poll until shutdown is requested; never start another cycle after the request.

    ``threading.Event`` makes the idle wait interruptible, so SIGTERM does not
    leave the process sleeping for a full polling interval. An in-flight cycle
    is allowed to finish its current bounded batch before exit.
    """
    stop_event = stop_event or threading.Event()
    instance_id = os.getenv("RANI_WORKER_INSTANCE_ID") or f"{socket.gethostname()}-{os.getpid()}"
    logger.info("Webhook worker %s started", instance_id)
    while not stop_event.is_set():
        run_once(instance_id, batch_size=batch_size)
        if stop_event.wait(max(0.5, poll_seconds)):
            break
    logger.info("Webhook worker %s stopped gracefully", instance_id)


def main() -> None:
    stop_event = threading.Event()
    def request_shutdown(signum, _frame):
        logger.info("Received signal %s; finishing current cycle before shutdown", signum)
        stop_event.set()
    signal.signal(signal.SIGTERM, request_shutdown)
    signal.signal(signal.SIGINT, request_shutdown)
    run(stop_event=stop_event)


if __name__ == "__main__":
    main()
