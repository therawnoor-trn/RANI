from datetime import datetime, timezone
from fastapi import APIRouter, Depends, Header, HTTPException, Request, Response, Cookie
from sqlalchemy.orm import Session
from app.core.config import settings
from app.db.session import get_db
from app.services.sessions import resolve_session, revoke_session

router = APIRouter(prefix="/v1/auth", tags=["authentication"])
COOKIE_NAME = "rani_session"

def _token(authorization: str | None, session_header: str | None, cookie_token: str | None = None) -> str:
    if authorization and authorization.lower().startswith("bearer "):
        return authorization[7:].strip()
    if session_header:
        return session_header.strip()
    if cookie_token:
        return cookie_token.strip()
    raise HTTPException(status_code=401, detail="A valid RANI session is required")

def _check_origin(request: Request) -> None:
    origin = request.headers.get("origin")
    if not origin or origin.rstrip("/") != settings.web_base_url.rstrip("/"):
        raise HTTPException(status_code=403, detail="A matching browser Origin is required")

@router.post("/session/cookie", status_code=204)
def establish_session_cookie(request: Request, response: Response,
        authorization: str | None = Header(default=None),
        db: Session = Depends(get_db)):
    """Exchange a token issued after trusted identity verification for a browser cookie."""
    _check_origin(request)
    token = _token(authorization, None)
    row = resolve_session(db, token)
    if row is None:
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    expires_at = row.expires_at if row.expires_at.tzinfo else row.expires_at.replace(tzinfo=timezone.utc)
    response.set_cookie(COOKIE_NAME, token, httponly=True, secure=settings.environment.lower() == "production",
                        samesite="lax", path="/", max_age=max(0, int((expires_at - datetime.now(timezone.utc)).total_seconds())))
    response.status_code = 204
    return response

@router.get("/session")
def session_info(authorization: str | None = Header(default=None),
                 session_header: str | None = Header(default=None, alias="X-RANI-Session"),
                 cookie_token: str | None = Cookie(default=None, alias=COOKIE_NAME),
                 db: Session = Depends(get_db)):
    row = resolve_session(db, _token(authorization, session_header, cookie_token))
    if row is None:
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    user = db.get(User, row.user_id)
    if user is None:
        raise HTTPException(status_code=401, detail="RANI account no longer exists")
    return {"authenticated": True, "user_id": row.user_id,
            "user": {"id": user.id, "email": user.email, "display_name": user.display_name},
            "expires_at": row.expires_at, "session_id": row.id}

@router.delete("/session", status_code=204)
def logout(request: Request, authorization: str | None = Header(default=None),
           session_header: str | None = Header(default=None, alias="X-RANI-Session"),
           cookie_token: str | None = Cookie(default=None, alias=COOKIE_NAME),
           db: Session = Depends(get_db)):
    _check_origin(request)
    token = _token(authorization, session_header, cookie_token)
    if not revoke_session(db, token):
        raise HTTPException(status_code=401, detail="Invalid or expired session")
    db.commit()
    response = Response(status_code=204)
    response.delete_cookie(COOKIE_NAME, path="/", httponly=True, secure=settings.environment.lower() == "production", samesite="lax")
    return response

# Provider-neutral OpenID Connect sign-in. Disabled until RANI_OIDC_* is configured.
from datetime import timedelta
from uuid import uuid4
from sqlalchemy import select, delete
from fastapi.responses import RedirectResponse
from fastapi import Cookie as CookieParam
from hashlib import sha256
import secrets
from app.models.identity import User
from app.models.oidc import OIDCIdentity, OIDCLoginTransaction
from app.services.oidc import authorization_url, discover, exchange_and_verify, random_token, state_digest
from app.services.sessions import issue_session
from app.services.onboarding import ensure_personal_workspace

@router.get("/oidc/start")
def oidc_start(db: Session = Depends(get_db)):
    metadata = discover()
    state, nonce, verifier, browser_binding = random_token(), random_token(), random_token(48), random_token()
    now = datetime.now(timezone.utc)
    db.execute(delete(OIDCLoginTransaction).where(OIDCLoginTransaction.expires_at < now))
    db.add(OIDCLoginTransaction(id=str(uuid4()), state_hash=state_digest(state), nonce=nonce,
        browser_binding_hash=sha256(browser_binding.encode()).hexdigest(), code_verifier=verifier,
        expires_at=now + timedelta(minutes=10)))
    db.commit()
    response = RedirectResponse(authorization_url(metadata, state, nonce, verifier), status_code=302)
    response.set_cookie("rani_oidc_binding", browser_binding, httponly=True, secure=settings.environment.lower() == "production",
        samesite="lax", path="/v1/auth/oidc", max_age=600)
    return response

def _find_oidc_email_account(db: Session, email: str):
    """Avoid silently linking a verified provider identity to an unverified password account."""
    user = db.scalar(select(User).where(User.email == email))
    if user is not None and user.password_hash and user.email_verified_at is None:
        raise HTTPException(status_code=409, detail="A password account already uses this email. Sign in with that account; Google sign-in cannot be linked automatically.")
    return user

@router.get("/oidc/callback")
def oidc_callback(code: str, state: str, request: Request, browser_binding: str | None = CookieParam(default=None, alias="rani_oidc_binding"), db: Session = Depends(get_db)):
    if not code or not state or len(state) > 512:
        raise HTTPException(status_code=400, detail="Invalid OIDC callback")
    transaction = db.scalar(select(OIDCLoginTransaction).where(
        OIDCLoginTransaction.state_hash == state_digest(state)))
    if transaction is None:
        raise HTTPException(status_code=400, detail="Invalid or already used OIDC state")
    if not browser_binding or not secrets.compare_digest(transaction.browser_binding_hash, sha256(browser_binding.encode()).hexdigest()):
        raise HTTPException(status_code=400, detail="OIDC login is not bound to this browser")
    expires = transaction.expires_at
    if expires.tzinfo is None:
        expires = expires.replace(tzinfo=timezone.utc)
    if expires <= datetime.now(timezone.utc):
        db.delete(transaction); db.commit()
        raise HTTPException(status_code=400, detail="OIDC login transaction expired")
    nonce, verifier = transaction.nonce, transaction.code_verifier
    claimed = db.execute(delete(OIDCLoginTransaction).where(
        OIDCLoginTransaction.id == transaction.id, OIDCLoginTransaction.state_hash == state_digest(state)))
    if claimed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=400, detail="OIDC login transaction was already used")
    db.commit()  # Atomic consume before exchanging the code; callback cannot be replayed.

    metadata = discover()
    claims = exchange_and_verify(metadata, code, verifier, nonce)
    issuer, subject, email = metadata["issuer"].rstrip("/"), str(claims["sub"]), str(claims["email"]).strip().lower()
    identity = db.scalar(select(OIDCIdentity).where(OIDCIdentity.issuer == issuer, OIDCIdentity.subject == subject))
    if identity:
        user = db.get(User, identity.user_id)
        if user is None:
            raise HTTPException(status_code=401, detail="Linked RANI account is unavailable")
        email_owner = db.scalar(select(User).where(User.email == email, User.id != user.id))
        if email_owner is not None:
            raise HTTPException(status_code=409, detail="Verified provider email is already linked to another RANI account")
        identity.email = email
        user.email = email
        user.email_verified_at = datetime.now(timezone.utc)
    else:
        user = _find_oidc_email_account(db, email)
        if user is None:
            user = User(id=str(uuid4()), email=email, display_name=(claims.get("name") or "")[:160] or None,
                        email_verified_at=datetime.now(timezone.utc))
            db.add(user); db.flush()
        else:
            user.email_verified_at = datetime.now(timezone.utc)
        identity = OIDCIdentity(id=str(uuid4()), user_id=user.id, issuer=issuer, subject=subject, email=email)
        db.add(identity)
    ensure_personal_workspace(db, user)
    token, session = issue_session(db, user.id, user_agent=request.headers.get("user-agent"),
        ip_hint=request.headers.get("x-real-ip") or (request.client.host if request.client else None))
    db.commit()
    # Deliver the one-time session token to the configured web origin in a POST body,
    # never in a URL/query string. The web tier verifies it and sets the HttpOnly cookie.
    from html import escape
    target = settings.web_base_url.rstrip("/") + "/api/rani/auth/oidc/complete"
    safe_target = escape(target, quote=True)
    safe_token = escape(token, quote=True)
    html = ("<!doctype html><html><head><meta charset=\"utf-8\"><title>Signing in to RANI</title></head>"
        "<body><p>Completing secure sign-in…</p><form id=\"handoff\" method=\"post\" action=\"" + safe_target + "\">"
        "<input type=\"hidden\" name=\"session_token\" value=\"" + safe_token + "\"></form>"
        "<script>document.getElementById('handoff').submit()</script></body></html>")
    response = Response(content=html, media_type="text/html", headers={"Cache-Control":"no-store", "Referrer-Policy":"no-referrer", "Content-Security-Policy":"default-src 'none'; script-src 'sha256-D8bn6h210xcqw719xwk6nnIRUHefocmT+xRsm6lNVnY='; form-action " + settings.web_base_url.rstrip("/") + "; base-uri 'none'"})
    response.delete_cookie("rani_oidc_binding", path="/v1/auth/oidc", httponly=True,
        secure=settings.environment.lower() == "production", samesite="lax")
    return response
