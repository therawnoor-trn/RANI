from datetime import datetime, timedelta, timezone
from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

import app.models  # register all ORM tables
from app.db.base import Base
from app.models.account_token import AccountToken
from app.models.identity import User, Workspace, WorkspaceMember
from app.services.onboarding import ensure_personal_workspace
from app.api.routes import native_auth
from app.services.sessions import resolve_session


@pytest.fixture
def db():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, expire_on_commit=False)()
    try:
        yield session
    finally:
        session.close()
        Base.metadata.drop_all(engine)
        engine.dispose()


def request():
    return SimpleNamespace(
        headers={"user-agent": "pytest"},
        client=SimpleNamespace(host="127.0.0.1"),
    )


def capture_tokens(monkeypatch):
    issued = []

    def send(user, token, purpose):
        issued.append((user.email, token, purpose))
        return True

    monkeypatch.setattr(native_auth, "_send_link", send)
    return issued


def test_register_verify_and_replay_is_rejected(db, monkeypatch):
    issued = capture_tokens(monkeypatch)
    result = native_auth.register(
        native_auth.RegisterInput(
            email=" Person@Example.com ",
            password="correct horse battery staple",
            display_name="Person",
        ),
        request(),
        db,
    )
    assert "created" in result["message"].lower()
    user = db.scalar(select(User).where(User.email == "person@example.com"))
    assert user is not None
    assert user.email_verified_at is None
    membership = db.scalar(select(WorkspaceMember).where(WorkspaceMember.user_id == user.id))
    assert membership is not None
    assert membership.role == "owner"
    assert issued[0][2] == "verify"

    token = issued[0][1]
    verified = native_auth.verify_email(native_auth.TokenInput(token=token), db)
    assert "verified" in verified["message"].lower()
    assert user.email_verified_at is not None
    with pytest.raises(HTTPException) as replay:
        native_auth.verify_email(native_auth.TokenInput(token=token), db)
    assert replay.value.status_code == 400


def test_password_reset_is_single_use_and_updates_password(db, monkeypatch):
    issued = capture_tokens(monkeypatch)
    user = User(
        id="user-1",
        email="person@example.com",
        password_hash=native_auth.hash_password("old password long enough"),
        email_verified_at=datetime.now(timezone.utc),
        failed_login_attempts=3,
    )
    db.add(user)
    db.commit()
    session_token, _ = native_auth.issue_session(db, user.id)
    assert resolve_session(db, session_token) is not None

    native_auth.request_password_reset(
        native_auth.ResetRequestInput(email=user.email),
        db,
    )
    reset_token = issued[-1][1]
    result = native_auth.complete_password_reset(
        native_auth.ResetCompleteInput(
            token=reset_token,
            password="new password long enough",
        ),
        db,
    )
    assert "updated" in result["message"].lower()
    assert native_auth.verify_password("new password long enough", user.password_hash)
    assert user.failed_login_attempts == 0
    assert resolve_session(db, session_token) is None
    with pytest.raises(HTTPException) as replay:
        native_auth.complete_password_reset(
            native_auth.ResetCompleteInput(
                token=reset_token,
                password="another password long enough",
            ),
            db,
        )
    assert replay.value.status_code == 400


def test_expired_verification_token_is_rejected(db):
    user = User(id="user-2", email="expired@example.com", password_hash=None)
    db.add(user)
    db.flush()
    db.add(AccountToken(
        id="token-2",
        user_id=user.id,
        token_hash=__import__("hashlib").sha256(b"expired-token-value-long-enough-123").hexdigest(),
        purpose="verify",
        expires_at=datetime.now(timezone.utc) - timedelta(minutes=1),
    ))
    db.commit()
    with pytest.raises(HTTPException) as expired:
        native_auth.verify_email(
            native_auth.TokenInput(token="expired-token-value-long-enough-123"),
            db,
        )
    assert expired.value.status_code == 400


def test_login_requires_verified_email_then_issues_session(db):
    user = User(
        id="user-3",
        email="login@example.com",
        password_hash=native_auth.hash_password("correct password long enough"),
    )
    db.add(user)
    db.commit()
    payload = native_auth.LoginInput(
        email=user.email,
        password="correct password long enough",
    )
    with pytest.raises(HTTPException) as unverified:
        native_auth.login(payload, request(), db)
    assert unverified.value.status_code == 403

    user.email_verified_at = datetime.now(timezone.utc)
    db.commit()
    result = native_auth.login(payload, request(), db)
    assert result["session_token"]
    assert result["user"]["email"] == user.email


def test_duplicate_registration_does_not_disclose_existing_account(db, monkeypatch):
    capture_tokens(monkeypatch)
    db.add(User(id="user-4", email="existing@example.com"))
    db.commit()
    result = native_auth.register(
        native_auth.RegisterInput(
            email="EXISTING@example.com",
            password="correct horse battery staple",
        ),
        request(),
        db,
    )
    assert "if the address can be registered" in result["message"].lower()
    assert db.scalar(select(User.id).where(User.email == "existing@example.com")) == "user-4"


def test_eighth_failed_login_locks_account(db):
    user = User(
        id="user-5",
        email="locked@example.com",
        password_hash=native_auth.hash_password("correct password long enough"),
        email_verified_at=datetime.now(timezone.utc),
        failed_login_attempts=0,
    )
    db.add(user)
    db.commit()
    wrong = native_auth.LoginInput(email=user.email, password="wrong password")
    for _ in range(8):
        with pytest.raises(HTTPException) as denied:
            native_auth.login(wrong, request(), db)
        assert denied.value.status_code == 401
    db.refresh(user)
    assert user.locked_until is not None
    with pytest.raises(HTTPException) as locked:
        native_auth.login(
            native_auth.LoginInput(email=user.email, password="correct password long enough"),
            request(),
            db,
        )
    assert locked.value.status_code == 429


def test_verification_resend_is_throttled_and_can_retry(db, monkeypatch):
    issued = capture_tokens(monkeypatch)
    user = User(
        id="user-6",
        email="resend@example.com",
        password_hash=native_auth.hash_password("correct password long enough"),
    )
    db.add(user)
    db.commit()
    first = native_auth.request_verification(
        native_auth.ResetRequestInput(email=user.email),
        db,
    )
    assert "verification" in first["message"].lower()
    assert len(issued) == 1

    native_auth.request_verification(
        native_auth.ResetRequestInput(email=user.email),
        db,
    )
    assert len(issued) == 1

    token_row = db.scalar(select(AccountToken).where(AccountToken.user_id == user.id))
    token_row.created_at = datetime.now(timezone.utc) - timedelta(minutes=3)
    db.commit()
    native_auth.request_verification(
        native_auth.ResetRequestInput(email=user.email),
        db,
    )
    assert len(issued) == 2


def test_existing_team_member_also_gets_one_personal_workspace(db):
    user = User(id="user-7", email="team@example.com", display_name="Team User")
    team = Workspace(id="team-1", name="Company", kind="business")
    db.add_all([user, team])
    db.flush()
    db.add(WorkspaceMember(
        id="member-team-1",
        workspace_id=team.id,
        user_id=user.id,
        role="member",
    ))
    db.commit()

    personal = ensure_personal_workspace(db, user)
    db.commit()
    assert personal.kind == "personal"
    memberships = db.scalars(
        select(WorkspaceMember).where(WorkspaceMember.user_id == user.id)
    ).all()
    assert len(memberships) == 2
    assert any(m.role == "owner" and m.workspace_id == personal.id for m in memberships)

    same_personal = ensure_personal_workspace(db, user)
    assert same_personal.id == personal.id
    assert len(db.scalars(
        select(WorkspaceMember).where(WorkspaceMember.user_id == user.id)
    ).all()) == 2
