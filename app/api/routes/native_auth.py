"""Native email/password account lifecycle for RANI."""
from datetime import datetime, timedelta, timezone
from uuid import uuid4
from hashlib import sha256
from secrets import token_urlsafe
import re
from fastapi import APIRouter, Depends, Header, HTTPException, Request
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


@router.post("/register", status_code=202)
def register(payload: RegisterInput, request: Request, db: Session = Depends(get_db)):
    email = _email(payload.email)
    if db.scalar(select(User.id).where(User.email == email)):
        # Do not disclose whether an account exists.
        return {"message": "If the address can be registered, a verification email will be sent."}
    user = User(id=str(uuid4()), email=email, display_name=(payload.display_name or "").strip()[:160] or None,
        password_hash=hash_password(payload.password), failed_login_attempts=0)
    db.add(user)
    try:
        db.flush()
        ensure_personal_workspace(db, user)
        token = _new_token(db, user, "verify", timedelta(hours=24))
        db.commit()
    except Exception:
        db.rollback()
        raise HTTPException(status_code=409, detail="Account could not be created. Please try again.")
    delivered = _send_link(user, token, "verify")
    return {"message": "Account created. Check your email for verification." if delivered else "Account created, but email delivery is not configured. Contact the RANI administrator to enable verification email delivery."}


@router.post("/verification/request", status_code=202)
def request_verification(payload: ResetRequestInput, db: Session = Depends(get_db)):
    email = _email(payload.email)
    user = db.scalar(select(User).where(User.email == email))
    if user and user.password_hash and user.email_verified_at is None:
        now = datetime.now(timezone.utc)
        latest = db.scalar(select(AccountToken).where(
            AccountToken.user_id == user.id,
            AccountToken.purpose == "verify",
            AccountToken.consumed_at.is_(None),
        ).order_by(AccountToken.created_at.desc()))
        latest_created = latest.created_at if latest else None
        if latest_created and latest_created.tzinfo is None:
            latest_created = latest_created.replace(tzinfo=timezone.utc)
        if latest_created is None or latest_created <= now - timedelta(minutes=2):
            token = _new_token(db, user, "verify", timedelta(hours=24))
            db.commit()
            _send_link(user, token, "verify")
    # Same response for unknown, verified, and pending accounts.
    return {"message": "If an eligible account needs verification, a new email will be sent."}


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
    user = db.scalar(select(User).where(User.email == email).with_for_update())
    # Perform a dummy scrypt check for unknown users to reduce timing-based enumeration.
    if user is None or not user.password_hash:
        hash_password("dummy-password-never-used")
        raise HTTPException(status_code=401, detail="Email or password is incorrect")
    now = datetime.now(timezone.utc)
    locked = user.locked_until
    if locked and (locked if locked.tzinfo else locked.replace(tzinfo=timezone.utc)) > now:
        raise HTTPException(status_code=429, detail="Too many attempts. Try again later.")
    if not verify_password(payload.password, user.password_hash):
        # Atomic counter update prevents concurrent failed attempts from being lost.
        next_attempt = User.failed_login_attempts + 1
        db.execute(update(User).where(User.id == user.id).values(
            failed_login_attempts=case((next_attempt >= 8, 0), else_=next_attempt),
            locked_until=case((next_attempt >= 8, now + timedelta(minutes=15)), else_=User.locked_until),
        ).execution_options(synchronize_session=False))
        db.commit()
        raise HTTPException(status_code=401, detail="Email or password is incorrect")
    if user.email_verified_at is None:
        raise HTTPException(status_code=403, detail="Verify your email before signing in")
    user.failed_login_attempts = 0
    user.locked_until = None
    token, session = issue_session(db, user.id, user_agent=request.headers.get("user-agent"), ip_hint=request.client.host if request.client else None)
    db.commit()
    return {"session_token": token, "expires_at": session.expires_at, "user": {"id": user.id, "email": user.email, "display_name": user.display_name}}


@router.post("/password-reset/request", status_code=202)
def request_password_reset(payload: ResetRequestInput, db: Session = Depends(get_db)):
    email = _email(payload.email)
    user = db.scalar(select(User).where(User.email == email))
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
    ).values(revoked_at=now).execution_options(synchronize_session=False))
    db.commit()
    return {"message": "Password updated. Sign in with your new password."}
