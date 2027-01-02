from datetime import datetime, timedelta, timezone

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.main import app
from app.db.base import Base
from app.db.session import get_db
from app.models.identity import User, Workspace, WorkspaceMember
from app.models.connected_account import ConnectedAccount
from app.models.conversation import Conversation, Message


@pytest.fixture
def client(monkeypatch):
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    db = Session()
    db.add_all([
        User(id="u1", email="u1@test.dev"),
        User(id="u2", email="u2@test.dev"),
        Workspace(id="w1", name="Workspace", kind="business"),
        Workspace(id="w2", name="Other", kind="business"),
    ])
    db.flush()
    db.add_all([
        WorkspaceMember(id="m1", workspace_id="w1", user_id="u1", role="owner"),
        WorkspaceMember(id="m2", workspace_id="w2", user_id="u2", role="owner"),
    ])
    db.commit()
    db.close()

    def override_db():
        session = Session()
        try:
            yield session
        finally:
            session.close()

    app.dependency_overrides[get_db] = override_db
    app.state.test_session_factory = Session
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    del app.state.test_session_factory
    engine.dispose()


HEADERS = {"X-API-Key": "dev-only-change-me", "X-Actor-ID": "u1"}


def add_message(db, *, workspace_id="w1", account_id="a1", provider="telegram",
                message_id="msg-1", thread_id="thread-1", body="Hello RANI",
                direction="inbound", timestamp=None):
    timestamp = timestamp or datetime.now(timezone.utc)
    account = db.get(ConnectedAccount, account_id)
    if account is None:
        account = ConnectedAccount(
            id=account_id, workspace_id=workspace_id, provider=provider,
            provider_account_id=f"{provider}-{account_id}", display_label=f"{provider} account",
            status="connected", provider_metadata={},
        )
        db.add(account)
        db.flush()
    conversation = db.get(Conversation, f"c-{account_id}-{thread_id}")
    if conversation is None:
        conversation = Conversation(
            id=f"c-{account_id}-{thread_id}", workspace_id=workspace_id,
            connected_account_id=account_id, provider=provider,
            provider_thread_id=thread_id, participant_id="participant-1",
            participant_name="RANI Client", last_message_at=timestamp,
            last_message_preview=body[:500],
        )
        db.add(conversation)
        db.flush()
    db.add(Message(
        id=message_id, workspace_id=workspace_id, conversation_id=conversation.id,
        connected_account_id=account_id, provider=provider,
        provider_message_id=f"provider-{message_id}", direction=direction,
        sender_id="participant-1", sender_name="RANI Client", body=body,
        content_type="text", provider_timestamp=timestamp, raw_metadata={},
    ))
    db.commit()


def test_message_search_requires_api_key(client):
    response = client.get("/v1/messages/search?workspace_id=w1&q=hello", headers={"X-Actor-ID": "u1"})
    assert response.status_code == 401


def test_message_search_requires_workspace_membership(client):
    response = client.get(
        "/v1/messages/search?workspace_id=w2&q=hello",
        headers={**HEADERS, "X-Actor-ID": "u1"},
    )
    assert response.status_code == 404


def test_message_search_returns_normalized_workspace_messages_and_filters(client):
    db = app.state.test_session_factory()
    now = datetime.now(timezone.utc)
    add_message(db, message_id="newer", body="A useful project brief", timestamp=now,
                provider="telegram", direction="inbound")
    add_message(db, message_id="older", body="A useful older brief",
                timestamp=now - timedelta(days=3), provider="gmail", account_id="a2",
                direction="outbound")
    add_message(db, workspace_id="w2", account_id="a3", provider="gmail",
                message_id="other-workspace", body="A useful private brief")
    db.close()

    response = client.get(
        "/v1/messages/search?workspace_id=w1&q=useful&provider=gmail&direction=outbound&limit=10",
        headers=HEADERS,
    )
    assert response.status_code == 200, response.text
    data = response.json()
    assert len(data["items"]) == 1
    item = data["items"][0]
    assert item["id"] == "older"
    assert item["provider"] == "gmail"
    assert item["direction"] == "outbound"
    assert item["account_id"] == "a2"
    assert data["has_more"] is False


def test_message_search_treats_like_wildcards_as_literal_text(client):
    db = app.state.test_session_factory()
    add_message(db, message_id="literal", body="100%_real result")
    add_message(db, message_id="wildcard", body="100xxreal result")
    db.close()

    response = client.get(
        "/v1/messages/search?workspace_id=w1&q=%25_",
        headers=HEADERS,
    )
    assert response.status_code == 200, response.text
    assert [item["id"] for item in response.json()["items"]] == ["literal"]


def test_message_search_rejects_invalid_provider_and_date_range(client):
    invalid_provider = client.get(
        "/v1/messages/search?workspace_id=w1&q=hello&provider=carrier-pigeon",
        headers=HEADERS,
    )
    assert invalid_provider.status_code == 422

    inverted_range = client.get(
        "/v1/messages/search?workspace_id=w1&q=hello&after=2026-12-31T00:00:00Z&before=2026-01-01T00:00:00Z",
        headers=HEADERS,
    )
    assert inverted_range.status_code == 422
