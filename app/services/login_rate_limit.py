"""Database-backed, privacy-preserving login throttling shared across API replicas."""
from datetime import datetime, timedelta, timezone
from hashlib import sha256
import hmac
from sqlalchemy import case, delete
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.dialects.sqlite import insert as sqlite_insert
from sqlalchemy.orm import Session
from app.core.config import settings
from app.models.auth_login_attempt import AuthLoginAttempt
WINDOW = timedelta(minutes=5)
IP_LIMIT = 60
EMAIL_IP_LIMIT = 10

def _bucket_hash(kind: str, email: str, ip: str) -> str:
    secret = settings.app_secret.encode("utf-8")
    material = ("rani-login:" + kind + ":" + email + ":" + ip).encode("utf-8")
    return hmac.new(secret, material, sha256).hexdigest()

def _consume(db: Session, key: str, now: datetime, limit: int) -> bool:
    cutoff = now - WINDOW
    table = AuthLoginAttempt.__table__
    dialect = db.get_bind().dialect.name
    insert = pg_insert if dialect == "postgresql" else sqlite_insert if dialect == "sqlite" else None
    if insert is None:
        raise RuntimeError("Login throttling is unsupported for this database dialect")
    statement = insert(table).values(bucket_hash=key, window_started_at=now, attempts=1)
    statement = statement.on_conflict_do_update(index_elements=[table.c.bucket_hash], set_={
        "window_started_at": case((table.c.window_started_at <= cutoff, now), else_=table.c.window_started_at),
        "attempts": case((table.c.window_started_at <= cutoff, 1), else_=table.c.attempts + 1),
    }).returning(table.c.attempts)
    attempts = db.execute(statement).scalar_one()
    db.commit()
    return attempts <= limit

def check_auth_rate_limit(db: Session, action: str, email: str, ip: str, *, ip_limit: int = 60, pair_limit: int = 10) -> bool:
    """Apply action-specific source and email/source throttles without storing PII."""
    now = datetime.now(timezone.utc)
    db.execute(delete(AuthLoginAttempt).where(AuthLoginAttempt.window_started_at < now - timedelta(days=1)))
    ip_allowed = _consume(db, _bucket_hash(action + "-ip", "", ip), now, ip_limit)
    pair_allowed = _consume(db, _bucket_hash(action + "-email-ip", email, ip), now, pair_limit)
    return ip_allowed and pair_allowed

def check_login_rate_limit(db: Session, email: str, ip: str) -> bool:
    """Limit one source IP and each email/IP pair without locking the account itself."""
    return check_auth_rate_limit(db, "login", email, ip, ip_limit=60, pair_limit=10)

def clear_login_email_bucket(db: Session, email: str, ip: str) -> None:
    key = _bucket_hash("login-email-ip", email, ip)
    db.execute(delete(AuthLoginAttempt).where(AuthLoginAttempt.bucket_hash == key))
    db.commit()
