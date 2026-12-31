from datetime import datetime, timedelta, timezone
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.db.base import Base
from app.models.identity import User
from app.models.session import UserSession
from app.services.sessions import issue_session, resolve_session, revoke_session


def test_session_token_is_opaque_and_only_hash_is_stored():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    db.add(User(id="u-session", email="session@example.com")); db.commit()
    token, row = issue_session(db, "u-session", hours=2)
    db.commit()
    assert token and len(token) > 50
    assert row.token_hash != token
    assert resolve_session(db, token).user_id == "u-session"
    db.close(); engine.dispose()


def test_revoked_session_is_rejected():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    db.add(User(id="u-session", email="session@example.com")); db.commit()
    token, _ = issue_session(db, "u-session"); db.commit()
    assert revoke_session(db, token) is True
    db.commit()
    assert resolve_session(db, token) is None
    assert revoke_session(db, token) is False
    db.close(); engine.dispose()


def test_expired_session_is_rejected():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    db.add(User(id="u-session", email="session@example.com")); db.commit()
    token, row = issue_session(db, "u-session"); row.expires_at = datetime.now(timezone.utc) - timedelta(minutes=1); db.commit()
    assert resolve_session(db, token) is None
    db.close(); engine.dispose()


def test_session_lifetime_is_bounded():
    import pytest
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    db.add(User(id="u-session", email="session@example.com")); db.commit()
    with pytest.raises(ValueError):
        issue_session(db, "u-session", hours=24 * 31)
    db.close(); engine.dispose()


def test_invalid_or_oversized_session_tokens_are_rejected_without_lookup():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    db = sessionmaker(bind=engine)()
    try:
        assert resolve_session(db, "") is None
        assert resolve_session(db, "x" * 513) is None
        assert resolve_session(db, "☃") is None
        assert revoke_session(db, "x" * 513) is False
    finally:
        db.close(); engine.dispose()
