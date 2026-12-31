from fastapi import Header, HTTPException, status, Depends, Request, Cookie
from sqlalchemy.orm import Session
from app.core.config import settings
from app.db.session import get_db
from app.services.sessions import resolve_session

async def require_api_key(x_api_key: str | None = Header(default=None)) -> str:
    # Server-to-server bridge credential. Never expose this value to browser code.
    if not x_api_key or x_api_key != settings.api_key:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail="Invalid or missing API key")
    return x_api_key

def require_actor_id(request: Request, db: Session = Depends(get_db),
                     authorization: str | None = Header(default=None),
                     rani_session: str | None = Header(default=None, alias="X-RANI-Session"),
                     cookie_session: str | None = Cookie(default=None, alias="rani_session"),
                     x_actor_id: str | None = Header(default=None)) -> str:
    """Resolve identity from an opaque session; legacy actor header is development-only."""
    token = None
    if authorization and authorization.lower().startswith("bearer "):
        token = authorization[7:].strip()
    elif rani_session:
        token = rani_session.strip()
    elif cookie_session:
        token = cookie_session.strip()
    if token:
        session = resolve_session(db, token)
        if session is None:
            raise HTTPException(status_code=401, detail="Invalid or expired session")
        return session.user_id
    if settings.environment == "development" and settings.allow_dev_actor_header and x_actor_id:
        return x_actor_id
    raise HTTPException(status_code=401, detail="A valid RANI session is required")
