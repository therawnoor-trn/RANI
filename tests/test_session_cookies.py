from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.db.base import Base
from app.db.session import get_db
from app.main import app
from app.models.identity import User, Workspace, WorkspaceMember
from app.services.sessions import issue_session
from app.core.config import settings


def _client_with_session():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    db = factory()
    db.add(User(id="cookie-user", email="cookie@example.com"))
    db.add(Workspace(id="cookie-workspace", name="Cookie workspace", kind="personal"))
    db.add(WorkspaceMember(id="cookie-member", workspace_id="cookie-workspace", user_id="cookie-user", role="owner")); db.commit()
    token, _ = issue_session(db, "cookie-user", hours=2); db.commit(); db.close()
    def override_db():
        session = factory()
        try: yield session
        finally: session.close()
    app.dependency_overrides[get_db] = override_db
    return TestClient(app), token, engine

def test_session_cookie_exchange_is_http_only_and_session_is_usable():
    client, token, engine = _client_with_session()
    try:
        response = client.post("/v1/auth/session/cookie", headers={"Authorization": f"Bearer {token}", "Origin": settings.web_base_url})
        assert response.status_code == 204
        cookie = response.headers["set-cookie"].lower()
        assert "httponly" in cookie and "samesite=lax" in cookie and "path=/" in cookie
        info = client.get("/v1/auth/session")
        assert info.status_code == 200 and info.json()["user_id"] == "cookie-user"
    finally:
        app.dependency_overrides.clear(); client.close(); engine.dispose()

def test_session_cookie_exchange_rejects_foreign_origin():
    client, token, engine = _client_with_session()
    try:
        response = client.post("/v1/auth/session/cookie", headers={
            "Authorization": f"Bearer {token}", "Origin": "https://attacker.example"})
        assert response.status_code == 403
    finally:
        app.dependency_overrides.clear(); client.close(); engine.dispose()

def test_logout_revokes_cookie_session_and_clears_cookie():
    client, token, engine = _client_with_session()
    try:
        assert client.post("/v1/auth/session/cookie", headers={"Authorization": f"Bearer {token}", "Origin": settings.web_base_url}).status_code == 204
        response = client.delete("/v1/auth/session", headers={"Origin": settings.web_base_url})
        assert response.status_code == 204
        assert "max-age=0" in response.headers["set-cookie"].lower()
        assert client.get("/v1/auth/session").status_code == 401
    finally:
        app.dependency_overrides.clear(); client.close(); engine.dispose()


def test_protected_api_accepts_http_only_session_cookie_as_identity():
    client, token, engine = _client_with_session()
    try:
        assert client.post("/v1/auth/session/cookie", headers={"Authorization": f"Bearer {token}", "Origin": settings.web_base_url}).status_code == 204
        response = client.get("/v1/workspaces", headers={"X-API-Key": "dev-only-change-me"})
        assert response.status_code == 200
        assert response.json()[0]["id"] == "cookie-workspace"
    finally:
        app.dependency_overrides.clear(); client.close(); engine.dispose()


def test_session_cookie_exchange_rejects_missing_origin():
    client, token, engine = _client_with_session()
    try:
        response = client.post("/v1/auth/session/cookie", headers={"Authorization": f"Bearer {token}"})
        assert response.status_code == 403
    finally:
        app.dependency_overrides.clear(); client.close(); engine.dispose()


def test_logout_rejects_missing_origin():
    client, token, engine = _client_with_session()
    try:
        assert client.post("/v1/auth/session/cookie", headers={"Authorization": f"Bearer {token}", "Origin": settings.web_base_url}).status_code == 204
        response = client.delete("/v1/auth/session")
        assert response.status_code == 403
    finally:
        app.dependency_overrides.clear(); client.close(); engine.dispose()
