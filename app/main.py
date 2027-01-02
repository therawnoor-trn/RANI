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

app = FastAPI(title=settings.app_name, version="0.3.0")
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
