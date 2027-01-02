import os
from contextlib import asynccontextmanager
from threading import Event, Thread

from fastapi import FastAPI
from app.core.config import settings
from app.api.routes.health import router as health_router
from app.api.routes.system import router as system_router
from app.api.routes.workspaces import router as workspaces_router
from app.api.routes.connections import router as connections_router, public_router as public_connections_router
from app.api.routes.approvals import router as approvals_router
from app.api.routes.auth import router as auth_router
from app.api.routes.native_auth import router as native_auth_router
from app.api.routes.personal_agent import router as personal_agent_router
from app.api.routes.notifications import router as notifications_router
from app.api.routes.messages import router as messages_router


@asynccontextmanager
async def lifespan(_app):
    """Optionally run the durable webhook worker alongside the API process."""
    stop_event = None
    worker_thread = None
    worker_enabled = os.getenv("RANI_WEBHOOK_WORKER_ENABLED", "false").strip().lower() in {
        "1", "true", "yes", "on",
    }
    if worker_enabled:
        from app.services.webhook_worker import run as run_webhook_worker

        stop_event = Event()
        worker_thread = Thread(
            target=run_webhook_worker,
            kwargs={"stop_event": stop_event},
            name="rani-webhook-worker",
            daemon=True,
        )
        worker_thread.start()
    try:
        yield
    finally:
        if stop_event is not None:
            stop_event.set()
        if worker_thread is not None:
            worker_thread.join(timeout=10)


app = FastAPI(title=settings.app_name, version="0.3.0", lifespan=lifespan)
app.include_router(health_router)
app.include_router(system_router)
app.include_router(workspaces_router)
app.include_router(connections_router)
app.include_router(public_connections_router)
app.include_router(approvals_router)
app.include_router(auth_router)
app.include_router(native_auth_router)
app.include_router(personal_agent_router)
app.include_router(notifications_router)
app.include_router(messages_router)
