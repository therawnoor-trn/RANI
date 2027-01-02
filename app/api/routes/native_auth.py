"""Native email/password account lifecycle for RANI."""
from datetime import datetime, timedelta, timezone
from ipaddress import ip_address
from uuid import uuid4
from hashlib import sha256
from secrets import token_urlsafe
import re
from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, Request
from pydantic import BaseModel, Field
from sqlalchemy import select, delete, update, case
from sqlalchemy.orm import Session
from app.core.config import settings
from app.core.security import require_api_key
from app.db.session import get_db
from app.models.identity import User
from app.models.account_token import AccountToken
from app.models.session import UserSession
from app.services.passwords import hash_password, verify_password
from app.services.sessions import issue_session
from app.services.account_mail import send_account_email
from app.services.onboarding import ensure_personal_workspace
from app.services.login_rate_limit import check_auth_rate_limit, check_login_rate_limit, clear_login_email_bucket

router = APIRouter(prefix="/v1/auth", tags=["native authentication"], dependencies=[Depends(require_api_key)])
EMAIL_RE = re.compile(r"^[^\s@]+@[^\s@]+\.[^\s@]+$")

class RegisterInput(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=12, max_length=1024)
    display_name: str | None = Field(default=None, max_length=160)

class LoginInput(BaseModel):
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=1024)

class TokenInput(BaseModel):
    token: str = Field(min_length=32, max_length=256)

class ResetRequestInput(BaseModel):
    email: str = Field(min_length=3, max_length=320)

class ResetCompleteInput(BaseModel):
    token: str = Field(min_length=32, max_length=256)
    password: str = Field(min_length=12, max_length=1024)


def _client_ip(request: Request) -> str:
    for candidate in (request.headers.get("x-rani-client-ip"), request.headers.get("x-real-ip")):
        if candidate:
            try:
                return str(ip_address(candidate.strip()))
            except ValueError:
                continue
    return request.client.host if request.client else "unknown"
def _email(value: str) -> str:
    value = value.strip().lower()
    if not EMAIL_RE.fullmatch(value):
        raise HTTPException(status_code=422, detail="Enter a valid email address")
    return value


def _new_token(db: Session, user: User, purpose: str, lifetime: timedelta) -> str:
    raw = token_urlsafe(48)
    db.execute(delete(AccountToken).where(AccountToken.user_id == user.id, AccountToken.purpose == purpose, AccountToken.consumed_at.is_(None)))
    db.add(AccountToken(id=str(uuid4()), user_id=user.id, token_hash=sha256(raw.encode()).hexdigest(), purpose=purpose,
        expires_at=datetime.now(timezone.utc) + lifetime))
    return raw


def _send_link(user: User, token: str, purpose: str) -> bool:
    base = settings.web_base_url.rstrip("/")
    if purpose == "verify":
        link = base + "/verify-email?token=" + token
        subject = "Verify your RANI account"
        body = "Welcome to RANI. Verify your email address using this one-time link (valid for 24 hours):\n\n" + link
    else:
        link = base + "/reset-password?token=" + token
        subject = "Reset your RANI password"
        body = "Use this one-time link to reset your RANI password (valid for 30 minutes):\n\n" + link
    return send_account_email(user.email, subject, body)


@router.post("/register", status_code=201)
def register(payload: RegisterInput, request: Request, db: Session = Depends(get_db)):
    email = _email(payload.email)
    client_ip = _client_ip(request)
    if not check_auth_rate_limit(db, "register", email, client_ip, ip_limit=30, pair_limit=5):
        raise HTTPException(status_code=429, detail="Too many account creation attempts. Try again later.")
    if db.scalar(select(User.id).where(User.email == email)):
        raise HTTPException(status_code=409, detail="Unable to create account with these details.")
    user = User(id=str(uuid4()), email=email, display_name=(payload.display_name or "").strip()[:160] or None,
        password_hash=hash_password(payload.password), email_verified_at=None, failed_login_attempts=0)
    db.add(user)
    try:
        db.flush()
        ensure_personal_workspace(db, user)
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(status_code=409, detail="Account could not be created. Please try again.")
    return {"message": "Account created successfully. Sign in to continue.",
        "user": {"id": user.id, "email": user.email, "display_name": user.display_name}}


@router.post("/verification/request", status_code=202)
def request_verification(payload: ResetRequestInput):
    # Email verification is intentionally disabled for native password accounts.
    _email(payload.email)
    return {"message": "Email verification is not required for RANI accounts."}


@router.post("/verify-email")
def verify_email(payload: TokenInput, db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    row = db.scalar(select(AccountToken).where(AccountToken.token_hash == sha256(payload.token.encode()).hexdigest(), AccountToken.purpose == "verify", AccountToken.consumed_at.is_(None)))
    if row is None:
        raise HTTPException(status_code=400, detail="Verification link is invalid or already used")
    user = db.get(User, row.user_id)
    if user is None:
        raise HTTPException(status_code=400, detail="Verification link is invalid")
    # Conditional update makes token consumption single-use even when requests race.
    consumed = db.execute(update(AccountToken).where(
        AccountToken.id == row.id,
        AccountToken.consumed_at.is_(None),
        AccountToken.expires_at > now,
    ).values(consumed_at=now).execution_options(synchronize_session=False))
    if consumed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=400, detail="Verification link is invalid, expired, or already used")
    user.email_verified_at = now
    db.commit()
    return {"message": "Email verified. You can now sign in."}


@router.post("/login")
def login(payload: LoginInput, request: Request, db: Session = Depends(get_db)):
    email = _email(payload.email)
    client_ip = _client_ip(request)
    if not check_login_rate_limit(db, email, client_ip):
        raise HTTPException(status_code=429, detail="Too many sign-in attempts. Wait a few minutes and try again.")
    user = db.scalar(select(User).where(User.email == email))
    # Perform a dummy scrypt check for unknown users to reduce timing-based enumeration.
    if user is None or not user.password_hash:
        hash_password("dummy-password-never-used")
        raise HTTPException(status_code=401, detail="Email or password is incorrect")
    now = datetime.now(timezone.utc)
    if not verify_password(payload.password, user.password_hash):
        db.commit()
        raise HTTPException(status_code=401, detail="Email or password is incorrect")
    user.failed_login_attempts = 0
    user.locked_until = None
    clear_login_email_bucket(db, email, client_ip)
    token, session = issue_session(db, user.id, user_agent=request.headers.get("user-agent"), ip_hint=client_ip)
    db.commit()
    return {"session_token": token, "expires_at": session.expires_at, "user": {"id": user.id, "email": user.email, "display_name": user.display_name}}


@router.post("/password-reset/request", status_code=202)
def request_password_reset(payload: ResetRequestInput, request: Request, db: Session = Depends(get_db), background_tasks: BackgroundTasks | None = None):
    email = _email(payload.email)
    client_ip = _client_ip(request)
    if not check_auth_rate_limit(db, "password-reset", email, client_ip, ip_limit=30, pair_limit=3):
        return {"message": "If an eligible account exists, password reset instructions will be sent."}
    user = db.scalar(select(User).where(User.email == email).with_for_update())
    if user and user.password_hash:
        now = datetime.now(timezone.utc)
        latest = db.scalar(select(AccountToken).where(
            AccountToken.user_id == user.id,
            AccountToken.purpose == "reset",
            AccountToken.consumed_at.is_(None),
        ).order_by(AccountToken.created_at.desc()))
        latest_created = latest.created_at if latest else None
        if latest_created and latest_created.tzinfo is None:
            latest_created = latest_created.replace(tzinfo=timezone.utc)
        if latest_created is None or latest_created <= now - timedelta(minutes=2):
            token = _new_token(db, user, "reset", timedelta(minutes=30))
            db.commit()
            if background_tasks is not None:
                background_tasks.add_task(_send_link, user, token, "reset")
            else:
                _send_link(user, token, "reset")
    return {"message": "If an eligible account exists, password reset instructions will be sent."}


@router.post("/password-reset/complete")
def complete_password_reset(payload: ResetCompleteInput, db: Session = Depends(get_db)):
    now = datetime.now(timezone.utc)
    row = db.scalar(select(AccountToken).where(AccountToken.token_hash == sha256(payload.token.encode()).hexdigest(), AccountToken.purpose == "reset", AccountToken.consumed_at.is_(None)))
    if row is None:
        raise HTTPException(status_code=400, detail="Password reset link is invalid or already used")
    user = db.get(User, row.user_id)
    if user is None:
        raise HTTPException(status_code=400, detail="Password reset link is invalid")
    # Claim the token atomically before changing the password; concurrent replays lose.
    consumed = db.execute(update(AccountToken).where(
        AccountToken.id == row.id,
        AccountToken.consumed_at.is_(None),
        AccountToken.expires_at > now,
    ).values(consumed_at=now).execution_options(synchronize_session=False))
    if consumed.rowcount != 1:
        db.rollback()
        raise HTTPException(status_code=400, detail="Password reset link is invalid, expired, or already used")
    user.password_hash = hash_password(payload.password)
    user.failed_login_attempts = 0
    user.locked_until = None
    # A password reset invalidates every previously issued session.
    db.execute(update(UserSession).where(
        UserSession.user_id == user.id,
        UserSession.revoked_at.is_(None),
    ).values(revoked_at=now))
    db.commit()
    return {"message": "Password updated. Sign in with your new password."}
