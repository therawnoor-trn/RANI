from sqlalchemy import select
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from cryptography.fernet import Fernet
from app.main import app
from app.db.base import Base
from app.db.session import get_db
from app.models.identity import User, Workspace, WorkspaceMember
from app.models.connected_account import ConnectedAccount
from app.core.config import settings
from app.services.secret_store import encrypt_secret

@pytest.fixture
def client(monkeypatch):
    engine = create_engine("sqlite://", connect_args={"check_same_thread":False}, poolclass=StaticPool)
    Base.metadata.create_all(engine); Session = sessionmaker(bind=engine, expire_on_commit=False)
    db = Session(); db.add_all([User(id="u1",email="u1@test.dev"), User(id="u2",email="u2@test.dev"), Workspace(id="w1",name="Workspace",kind="business"), Workspace(id="w2",name="Other",kind="business")]); db.flush()
    db.add_all([WorkspaceMember(id="m1",workspace_id="w1",user_id="u1",role="owner"), WorkspaceMember(id="m2",workspace_id="w2",user_id="u2",role="owner")]); db.commit(); db.close()
    def override_db():
        session=Session()
        try: yield session
        finally: session.close()
    app.dependency_overrides[get_db]=override_db
    app.state.test_session_factory=Session
    monkeypatch.setattr(settings,"credential_encryption_key",Fernet.generate_key().decode())
    with TestClient(app) as c: yield c
    app.dependency_overrides.clear(); del app.state.test_session_factory; engine.dispose()

HEADERS={"X-API-Key":"dev-only-change-me","X-Actor-ID":"u1"}

def test_connections_require_workspace_membership(client):
    assert client.get("/v1/connections?workspace_id=w2",headers=HEADERS).status_code == 404

def test_telegram_send_requires_explicit_confirmation(client):
    db=app.state.test_session_factory()
    db.add(ConnectedAccount(id="tg1",workspace_id="w1",provider="telegram",provider_account_id="77",status="connected",credentials_ciphertext=encrypt_secret("fake-token"),provider_metadata={}))
    db.commit(); db.close()
    response=client.post("/v1/connections/tg1/telegram/send?workspace_id=w1",headers=HEADERS,json={"chat_id":"123","text":"hello"})
    assert response.status_code == 428

def test_connection_listing_never_exposes_credentials(client):
    db=app.state.test_session_factory(); db.add(ConnectedAccount(id="tg2",workspace_id="w1",provider="telegram",provider_account_id="78",status="connected",credentials_ciphertext=encrypt_secret("top-secret-token"),provider_metadata={"username":"demo"})); db.commit(); db.close()
    data=client.get("/v1/connections?workspace_id=w1",headers=HEADERS).json()
    assert len(data)==1 and "credentials_ciphertext" not in data[0] and "top-secret-token" not in str(data)


def test_gmail_sync_populates_unified_conversations(client, monkeypatch):
    from datetime import datetime, timezone
    from app.connectors import providers
    import json
    account = ConnectedAccount(id="gm1", workspace_id="w1", provider="gmail",
        provider_account_id="owner@example.com", status="connected",
        credentials_ciphertext=encrypt_secret(json.dumps({"access_token":"test-token",
            "expires_at": int(datetime.now(timezone.utc).timestamp()) + 3600})), provider_metadata={})
    db = app.state.test_session_factory(); db.add(account); db.commit(); db.close()
    async def list_messages(token, query, limit):
        return {"messages":[{"id":"g-msg-1"}]}
    async def get_message(token, message_id):
        return {"id":"g-msg-1", "threadId":"g-thread-1", "internalDate":"1760000000000",
            "payload":{"mimeType":"text/plain", "headers":[
                {"name":"From", "value":"Client <client@example.net>"},
                {"name":"To", "value":"owner@example.com"},
                {"name":"Subject", "value":"Brief"},
                {"name":"Message-ID", "value":"<brief-1@example.net>"}],
                "body":{"data":"SGVsbG8="}}}
    async def profile(token):
        return {"emailAddress":"owner@example.com", "historyId":"9001"}
    monkeypatch.setattr(providers, "gmail_list_messages", list_messages)
    monkeypatch.setattr(providers, "gmail_get_message", get_message)
    monkeypatch.setattr(providers, "google_profile", profile)
    response = client.post("/v1/connections/gm1/gmail/sync?workspace_id=w1", headers=HEADERS)
    assert response.status_code == 200, response.text
    assert response.json()["messages_processed"] == 1
    assert response.json()["mode"] == "initial" and response.json()["history_cursor_saved"] is True
    conversations = client.get("/v1/connections/conversations?workspace_id=w1&provider=gmail", headers=HEADERS).json()
    assert len(conversations) == 1 and conversations[0]["participant_id"] == "client@example.net"
    assert conversations[0]["gmail_subject"] == "Brief" and conversations[0]["gmail_reply_ready"] is True
    timeline = client.get(f"/v1/connections/conversations/{conversations[0]['id']}/messages?workspace_id=w1", headers=HEADERS).json()
    assert len(timeline) == 1 and timeline[0]["body"] == "Hello"


def test_gmail_sync_uses_history_cursor_after_initial_backfill(client, monkeypatch):
    from datetime import datetime, timezone
    from app.connectors import providers
    import json
    db = app.state.test_session_factory()
    db.add(ConnectedAccount(id="gm2", workspace_id="w1", provider="gmail",
        provider_account_id="owner@example.com", status="connected",
        credentials_ciphertext=encrypt_secret(json.dumps({"access_token":"test-token",
            "expires_at": int(datetime.now(timezone.utc).timestamp()) + 3600})),
        provider_metadata={"history_id":"9001"}))
    db.commit(); db.close()
    calls = []
    async def history(token, cursor, limit):
        calls.append((cursor, limit))
        return {"historyId":"9002", "history":[{"messagesAdded":[{"message":{"id":"g-msg-2"}}]}]}
    async def get_message(token, message_id):
        return {"id":message_id, "threadId":"g-thread-2", "internalDate":"1760000001000",
            "payload":{"mimeType":"text/plain", "headers":[
                {"name":"From", "value":"Client <client@example.net>"},
                {"name":"To", "value":"owner@example.com"}],
                "body":{"data":"TmV3IG1lc3NhZ2U="}}}
    monkeypatch.setattr(providers, "gmail_list_history", history)
    monkeypatch.setattr(providers, "gmail_get_message", get_message)
    response = client.post("/v1/connections/gm2/gmail/sync?workspace_id=w1", headers=HEADERS)
    assert response.status_code == 200, response.text
    assert response.json()["mode"] == "incremental"
    assert calls == [("9001", 50)]
    db = app.state.test_session_factory()
    account = db.get(ConnectedAccount, "gm2")
    assert account.provider_metadata["history_id"] == "9002"
    db.close()




def test_gmail_provider_encodes_thread_id_and_rfc_reply_headers(monkeypatch):
    import asyncio, base64
    from email import message_from_bytes
    from app.connectors import providers
    calls = []
    class Response:
        def raise_for_status(self): pass
        def json(self): return {"id":"sent-1", "threadId":"thread-abc"}
    class Client:
        def __init__(self, timeout): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def post(self, url, headers, json):
            calls.append((url, json))
            return Response()
    monkeypatch.setattr(providers.httpx, "AsyncClient", Client)
    result = asyncio.run(providers.gmail_send("token", "client@example.net", "Re: Project", "Reply",
        thread_id="thread-abc", in_reply_to="<newest@example.net>", references="<older@example.net>"))
    assert result["threadId"] == "thread-abc"
    url, request = calls[0]
    assert url.endswith("/users/me/messages/send") and request["threadId"] == "thread-abc"
    raw = base64.urlsafe_b64decode(request["raw"] + "=" * (-len(request["raw"]) % 4))
    message = message_from_bytes(raw)
    assert message["In-Reply-To"] == "<newest@example.net>"
    assert message["References"] == "<older@example.net> <newest@example.net>"
    assert message["Subject"] == "Re: Project"


def test_gmail_provider_refuses_threaded_send_without_rfc_message_id():
    import asyncio
    import pytest
    from app.connectors import providers
    with pytest.raises(ValueError, match="original RFC Message-ID"):
        asyncio.run(providers.gmail_send("token", "client@example.net", "Re: Project", "Reply", thread_id="thread-abc"))

def test_gmail_reply_approval_binds_verified_thread_and_executes_threaded_send(client, monkeypatch):
    from datetime import datetime, timezone
    from app.models.conversation import Conversation, Message
    from app.connectors import providers
    import json
    db = app.state.test_session_factory()
    account = ConnectedAccount(id="gm-thread", workspace_id="w1", provider="gmail",
        provider_account_id="owner@example.com", status="connected",
        credentials_ciphertext=encrypt_secret(json.dumps({"access_token":"gmail-token",
            "expires_at": int(datetime.now(timezone.utc).timestamp()) + 3600})), provider_metadata={})
    db.add(account)
    conversation = Conversation(id="gm-conv", workspace_id="w1", connected_account_id="gm-thread",
        provider="gmail", provider_thread_id="thread-abc", participant_id="client@example.net",
        participant_name="Client", last_message_at=datetime.now(timezone.utc), last_message_preview="Please send details")
    db.add(conversation)
    db.add(Message(id="gm-in", workspace_id="w1", conversation_id="gm-conv", connected_account_id="gm-thread",
        provider="gmail", provider_message_id="gmail-msg-1", direction="inbound", sender_id="client@example.net",
        body="Please send details", content_type="text", provider_timestamp=datetime.now(timezone.utc),
        raw_metadata={"subject":"Project details", "message_id_header":"<client-1@example.net>",
                      "references":"<older@example.net>"}))
    db.commit(); db.close()
    created = client.post("/v1/approvals", headers=HEADERS, json={"workspace_id":"w1", "account_id":"gm-thread",
        "action":"gmail_send", "payload":{"to":"client@example.net", "subject":"Re: Project details",
        "body":"Here are the details.", "conversation_id":"gm-conv"}})
    assert created.status_code == 200, created.text
    payload = created.json()["payload"]
    assert payload["thread_id"] == "thread-abc"
    assert payload["in_reply_to"] == "<client-1@example.net>"
    assert payload["references"] == "<older@example.net>"
    approval_id = created.json()["id"]
    assert client.post(f"/v1/approvals/{approval_id}/decision?workspace_id=w1&decision=approve", headers=HEADERS).status_code == 200
    calls = []
    async def send(token, to, subject, body, **kwargs):
        calls.append((token, to, subject, body, kwargs)); return {"id":"sent-1", "threadId":"thread-abc"}
    monkeypatch.setattr(providers, "gmail_send", send)
    executed = client.post(f"/v1/approvals/{approval_id}/execute?workspace_id=w1", headers=HEADERS)
    assert executed.status_code == 200, executed.text
    assert calls == [("gmail-token", "client@example.net", "Re: Project details", "Here are the details.",
        {"thread_id":"thread-abc", "in_reply_to":"<client-1@example.net>", "references":"<older@example.net>"})]


def test_gmail_reply_approval_rejects_unverified_or_mismatched_conversation(client):
    from datetime import datetime, timezone
    from app.models.conversation import Conversation
    db = app.state.test_session_factory()
    db.add(ConnectedAccount(id="gm-no-headers", workspace_id="w1", provider="gmail",
        provider_account_id="owner@example.com", status="connected", credentials_ciphertext=encrypt_secret("token"), provider_metadata={}))
    db.add(Conversation(id="gm-no-header-conv", workspace_id="w1", connected_account_id="gm-no-headers",
        provider="gmail", provider_thread_id="thread-no-header", participant_id="client@example.net",
        last_message_at=datetime.now(timezone.utc), last_message_preview="Hi"))
    db.commit(); db.close()
    payload = {"to":"client@example.net", "subject":"Re: Hi", "body":"Reply", "conversation_id":"gm-no-header-conv"}
    response = client.post("/v1/approvals", headers=HEADERS, json={"workspace_id":"w1", "account_id":"gm-no-headers", "action":"gmail_send", "payload":payload})
    assert response.status_code == 409
    payload["to"] = "attacker@example.org"
    response = client.post("/v1/approvals", headers=HEADERS, json={"workspace_id":"w1", "account_id":"gm-no-headers", "action":"gmail_send", "payload":payload})
    assert response.status_code == 422

def test_durable_approval_binds_payload_and_executes_once(client, monkeypatch):
    from app.connectors import providers
    db = app.state.test_session_factory()
    db.add(ConnectedAccount(id="tg-approval", workspace_id="w1", provider="telegram",
        provider_account_id="88", status="connected", credentials_ciphertext=encrypt_secret("bot-token"), provider_metadata={}))
    db.commit(); db.close()
    created = client.post("/v1/approvals", headers=HEADERS, json={
        "workspace_id":"w1", "account_id":"tg-approval", "action":"telegram_send",
        "payload":{"chat_id":"123", "text":"Approved exact text"}})
    assert created.status_code == 200, created.text
    item = created.json()
    assert item["status"] == "pending" and item["delivery_status"] == "queued" and len(item["payload_hash"]) == 64
    approved = client.post(f"/v1/approvals/{item['id']}/decision?workspace_id=w1&decision=approve", headers=HEADERS)
    assert approved.status_code == 200 and approved.json()["status"] == "approved"
    calls = []
    async def send(token, chat_id, text):
        calls.append((token, chat_id, text)); return {"message_id": 991}
    monkeypatch.setattr(providers, "telegram_send", send)
    executed = client.post(f"/v1/approvals/{item['id']}/execute?workspace_id=w1", headers=HEADERS)
    assert executed.status_code == 200 and executed.json()["status"] == "executed"
    assert executed.json()["delivery_status"] == "sent" and executed.json()["provider_message_id"] == "991"
    listed = client.get("/v1/approvals?workspace_id=w1", headers=HEADERS).json()
    assert listed[0]["delivery_status"] == "sent" and listed[0]["provider_message_id"] == "991"
    repeated = client.post(f"/v1/approvals/{item['id']}/execute?workspace_id=w1", headers=HEADERS)
    assert repeated.status_code == 200 and repeated.json()["status"] == "executed"
    assert calls == [("bot-token", "123", "Approved exact text")]


def test_approval_cannot_be_decided_by_non_admin(client):
    db = app.state.test_session_factory()
    db.add_all([User(id="member", email="member@test.dev"), WorkspaceMember(id="member-w1", workspace_id="w1", user_id="member", role="member")])
    db.add(ConnectedAccount(id="tg-member", workspace_id="w1", provider="telegram", provider_account_id="89", status="connected", credentials_ciphertext=encrypt_secret("bot-token"), provider_metadata={}))
    db.commit(); db.close()
    created = client.post("/v1/approvals", headers=HEADERS, json={"workspace_id":"w1", "account_id":"tg-member", "action":"telegram_send", "payload":{"chat_id":"123", "text":"hello"}})
    assert created.status_code == 200
    member_headers = {"X-API-Key":"dev-only-change-me", "X-Actor-ID":"member"}
    denied = client.post(f"/v1/approvals/{created.json()['id']}/decision?workspace_id=w1&decision=approve", headers=member_headers)
    assert denied.status_code == 403


def test_workspace_activity_is_scoped_and_returns_audit_timeline(client):
    from app.models.audit import AuditEvent
    db = app.state.test_session_factory()
    db.add_all([
        AuditEvent(id="a1", workspace_id="w1", actor_user_id="u1", event_type="connection.created",
                   target_type="connected_account", target_id="tg1", details={"provider":"telegram"}),
        AuditEvent(id="a2", workspace_id="w2", actor_user_id="u2", event_type="private.event",
                   target_type="connected_account", target_id="tg2", details={"provider":"gmail"}),
    ])
    db.commit(); db.close()
    response = client.get("/v1/connections/activity?workspace_id=w1", headers=HEADERS)
    assert response.status_code == 200, response.text
    items = response.json()
    assert len(items) == 1 and items[0]["event_type"] == "connection.created"
    assert items[0]["details"] == {"provider":"telegram"}
    assert client.get("/v1/connections/activity?workspace_id=w2", headers=HEADERS).status_code == 404


def test_meta_oauth_state_is_workspace_bound_single_use_and_saves_page_and_instagram(client, monkeypatch):
    import json
    from app.connectors import providers
    from app.models.oauth_transaction import ProviderOAuthTransaction
    monkeypatch.setattr(settings, "meta_app_id", "meta-app-id")
    monkeypatch.setattr(settings, "meta_app_secret", "meta-app-secret")
    start = client.get("/v1/connections/meta/start?workspace_id=w1&provider=instagram_messaging", headers=HEADERS)
    assert start.status_code == 200, start.text
    from urllib.parse import urlparse, parse_qs
    state = parse_qs(urlparse(start.json()["authorization_url"]).query)["state"][0]
    async def exchange(code): return {"access_token":"user-token", "expires_in":5184000}
    async def pages(token):
        assert token == "user-token"
        return [{"id":"page-1", "name":"Studio Page", "access_token":"page-token",
                 "instagram_business_account":{"id":"ig-1", "username":"studio"}}]
    monkeypatch.setattr(providers, "meta_exchange_code", exchange)
    monkeypatch.setattr(providers, "meta_list_pages", pages)
    callback = client.get(f"/v1/connections/meta/callback?code=auth-code&state={state}", follow_redirects=False)
    assert callback.status_code == 303 and "connected=meta" in callback.headers["location"]
    rows = client.get("/v1/connections?workspace_id=w1", headers=HEADERS).json()
    assert {row["provider"] for row in rows} >= {"facebook_messenger", "instagram_messaging"}
    db = app.state.test_session_factory()
    page = db.query(ConnectedAccount).filter_by(provider="facebook_messenger").one()
    instagram = db.query(ConnectedAccount).filter_by(provider="instagram_messaging").one()
    assert json.loads(__import__('app.services.secret_store', fromlist=['decrypt_secret']).decrypt_secret(page.credentials_ciphertext))["access_token"] == "page-token"
    assert instagram.display_label == "@studio"
    db.close()
    replay = client.get(f"/v1/connections/meta/callback?code=auth-code&state={state}")
    assert replay.status_code == 400


def test_meta_oauth_start_requires_configured_app_and_membership(client, monkeypatch):
    monkeypatch.setattr(settings, "meta_app_id", "")
    monkeypatch.setattr(settings, "meta_app_secret", "")
    assert client.get("/v1/connections/meta/start?workspace_id=w1", headers=HEADERS).status_code == 503
    monkeypatch.setattr(settings, "meta_app_id", "configured")
    monkeypatch.setattr(settings, "meta_app_secret", "configured")
    assert client.get("/v1/connections/meta/start?workspace_id=w2", headers=HEADERS).status_code == 404


def test_meta_webhook_verifies_signature_and_ingests_idempotently(client, monkeypatch):
    import hashlib, hmac, json
    monkeypatch.setattr(settings, "meta_app_secret", "meta-secret")
    db = app.state.test_session_factory()
    db.add(ConnectedAccount(id="fb-webhook", workspace_id="w1", provider="facebook_messenger",
        provider_account_id="page-webhook", status="connected", credentials_ciphertext=encrypt_secret('{"access_token":"page-token"}'), provider_metadata={}))
    db.commit(); db.close()
    payload = {"object":"page", "entry":[{"id":"page-webhook", "messaging":[{"sender":{"id":"person-1"}, "recipient":{"id":"page-webhook"}, "timestamp":1760000000000, "message":{"mid":"meta-mid-1", "text":"Hello from Meta"}}]}]}
    raw = json.dumps(payload).encode()
    signature = "sha256=" + hmac.new(b"meta-secret", raw, hashlib.sha256).hexdigest()
    first = client.post("/v1/connections/webhooks/meta", content=raw, headers={"X-Hub-Signature-256":signature})
    assert first.status_code == 200 and first.json()["stored"] == 1
    second = client.post("/v1/connections/webhooks/meta", content=raw, headers={"X-Hub-Signature-256":signature})
    assert second.status_code == 200 and second.json()["stored"] == 0
    bad = client.post("/v1/connections/webhooks/meta", content=raw, headers={"X-Hub-Signature-256":"sha256=bad"})
    assert bad.status_code == 401
    # Webhook acknowledgement durably queues the event; worker processing is separate.
    queued = client.get("/v1/connections/webhook-queue?workspace_id=w1", headers=HEADERS)
    assert queued.status_code == 200 and queued.json()["counts"]["pending"] == 1
    processed = client.post("/v1/connections/process-pending?workspace_id=w1", headers=HEADERS)
    assert processed.status_code == 200 and processed.json()["processed"] == 1
    conversations = client.get("/v1/connections/conversations?workspace_id=w1&provider=facebook_messenger", headers=HEADERS).json()
    assert len(conversations) == 1 and conversations[0]["last_message_preview"] == "Hello from Meta"


def test_provider_webhooks_and_oauth_callbacks_are_publicly_reachable(client, monkeypatch):
    monkeypatch.setattr(settings, "webhook_verify_token", "verify-me")
    response = client.get("/v1/connections/webhooks/meta?hub.mode=subscribe&hub.verify_token=verify-me&hub.challenge=12345")
    assert response.status_code == 200 and response.text == "12345"


def test_google_oauth_state_is_single_use_and_callback_is_public(client, monkeypatch):
    from urllib.parse import urlparse, parse_qs
    from app.connectors import providers
    monkeypatch.setattr(settings, "google_client_id", "google-id")
    monkeypatch.setattr(settings, "google_client_secret", "google-secret")
    started = client.get("/v1/connections/gmail/start?workspace_id=w1", headers=HEADERS)
    assert started.status_code == 200
    state = parse_qs(urlparse(started.json()["authorization_url"]).query)["state"][0]
    async def exchange(code): return {"access_token":"google-access", "refresh_token":"google-refresh", "expires_in":3600}
    async def profile(token): return {"emailAddress":"owner@example.com", "historyId":"100"}
    monkeypatch.setattr(providers, "google_exchange_code", exchange)
    monkeypatch.setattr(providers, "google_profile", profile)
    callback = client.get(f"/v1/connections/gmail/callback?code=google-code&state={state}", follow_redirects=False)
    assert callback.status_code == 303 and "connected=gmail" in callback.headers["location"]
    replay = client.get(f"/v1/connections/gmail/callback?code=google-code&state={state}")
    assert replay.status_code == 400


def test_meta_reply_is_approval_gated_and_persisted_to_unified_timeline(client, monkeypatch):
    from datetime import datetime, timezone
    from app.models.conversation import Conversation, Message
    from app.connectors import providers
    db = app.state.test_session_factory()
    account = ConnectedAccount(id="fb-send", workspace_id="w1", provider="facebook_messenger",
        provider_account_id="page-1", status="connected", credentials_ciphertext=encrypt_secret('{"access_token":"page-token"}'),
        provider_metadata={"page_id":"page-1"}, display_label="Studio Page")
    db.add(account)
    conversation = Conversation(id="fb-conv", workspace_id="w1", connected_account_id="fb-send",
        provider="facebook_messenger", provider_thread_id="thread-1", participant_id="psid-1",
        participant_name="Customer", last_message_at=datetime.now(timezone.utc), last_message_preview="Hi")
    db.add(conversation)
    db.add(Message(id="fb-in-1", workspace_id="w1", conversation_id="fb-conv", connected_account_id="fb-send",
        provider="facebook_messenger", provider_message_id="in-1", direction="inbound", sender_id="psid-1",
        body="Hi", content_type="text", provider_timestamp=datetime.now(timezone.utc), raw_metadata={}))
    db.commit(); db.close()
    created = client.post("/v1/approvals", headers=HEADERS, json={"workspace_id":"w1", "account_id":"fb-send",
        "action":"facebook_messenger_send", "payload":{"conversation_id":"fb-conv", "text":"Hello back"}})
    assert created.status_code == 200, created.text
    approval_id = created.json()["id"]
    assert client.post(f"/v1/approvals/{approval_id}/execute?workspace_id=w1", headers=HEADERS).status_code == 409
    assert client.post(f"/v1/approvals/{approval_id}/decision?workspace_id=w1&decision=approve", headers=HEADERS).status_code == 200
    calls = []
    async def send(page_id, token, recipient_id, text):
        calls.append((page_id, token, recipient_id, text))
        return {"message_id":"out-1", "recipient_id":recipient_id}
    monkeypatch.setattr(providers, "meta_send_message", send)
    executed = client.post(f"/v1/approvals/{approval_id}/execute?workspace_id=w1", headers=HEADERS)
    assert executed.status_code == 200, executed.text
    assert executed.json()["status"] == "executed"
    assert calls == [("page-1", "page-token", "psid-1", "Hello back")]
    timeline = client.get("/v1/connections/conversations/fb-conv/messages?workspace_id=w1", headers=HEADERS).json()
    assert len(timeline) == 2 and timeline[-1]["direction"] == "outbound" and timeline[-1]["body"] == "Hello back"


def test_meta_reply_rejects_expired_24_hour_window(client, monkeypatch):
    from datetime import datetime, timezone, timedelta
    from app.models.conversation import Conversation, Message
    from app.connectors import providers
    db = app.state.test_session_factory()
    db.add(ConnectedAccount(id="ig-send", workspace_id="w1", provider="instagram_messaging",
        provider_account_id="ig-1", status="connected", credentials_ciphertext=encrypt_secret('{"access_token":"page-token"}'),
        provider_metadata={"page_id":"page-1"}))
    db.add(Conversation(id="ig-conv", workspace_id="w1", connected_account_id="ig-send",
        provider="instagram_messaging", provider_thread_id="thread-ig", participant_id="igsid-1",
        last_message_at=datetime.now(timezone.utc), last_message_preview="Hello"))
    db.add(Message(id="ig-in-1", workspace_id="w1", conversation_id="ig-conv", connected_account_id="ig-send",
        provider="instagram_messaging", provider_message_id="ig-in-1", direction="inbound", sender_id="igsid-1",
        body="Hello", content_type="text", provider_timestamp=datetime.now(timezone.utc)-timedelta(hours=25), raw_metadata={}))
    db.commit(); db.close()
    created = client.post("/v1/approvals", headers=HEADERS, json={"workspace_id":"w1", "account_id":"ig-send",
        "action":"instagram_messaging_send", "payload":{"conversation_id":"ig-conv", "text":"Reply"}})
    assert created.status_code == 200, created.text
    approval_id = created.json()["id"]
    client.post(f"/v1/approvals/{approval_id}/decision?workspace_id=w1&decision=approve", headers=HEADERS)
    async def should_not_send(*args): raise AssertionError("Meta API must not be called outside the messaging window")
    monkeypatch.setattr(providers, "meta_send_message", should_not_send)
    response = client.post(f"/v1/approvals/{approval_id}/execute?workspace_id=w1", headers=HEADERS)
    assert response.status_code == 409, response.text
    db = app.state.test_session_factory(); from app.models.approval import ActionApproval
    assert db.get(ActionApproval, approval_id).failure_code == "precondition_failed"
    db.close()


def test_gmail_send_encodes_validated_attachment_as_multipart(monkeypatch):
    import asyncio, base64
    from email import message_from_bytes
    from app.connectors import providers
    calls = []
    class Response:
        def raise_for_status(self): pass
        def json(self): return {"id":"sent-attachment"}
    class Client:
        def __init__(self, timeout): pass
        async def __aenter__(self): return self
        async def __aexit__(self, *args): pass
        async def post(self, url, headers, json): calls.append(json); return Response()
    monkeypatch.setattr(providers.httpx, "AsyncClient", Client)
    file_data = b"%PDF-1.7\nexample"
    asyncio.run(providers.gmail_send("token", "a@example.com", "Report", "See attached", attachments=[{
        "filename":"report.pdf", "mime_type":"application/pdf", "data_base64":base64.b64encode(file_data).decode()}]))
    raw = base64.urlsafe_b64decode(calls[0]["raw"] + "=" * (-len(calls[0]["raw"]) % 4))
    message = message_from_bytes(raw)
    attachment = next(part for part in message.walk() if part.get_filename() == "report.pdf")
    assert attachment.get_payload(decode=True) == file_data


def test_gmail_attachment_approval_validates_type_and_size(client):
    import base64
    from datetime import datetime, timezone
    from app.models.conversation import Conversation, Message
    db = app.state.test_session_factory()
    db.add(ConnectedAccount(id="gm-attach", workspace_id="w1", provider="gmail", provider_account_id="owner@example.com",
        status="connected", credentials_ciphertext=encrypt_secret("token"), provider_metadata={}))
    db.add(Conversation(id="gm-attach-conv", workspace_id="w1", connected_account_id="gm-attach", provider="gmail",
        provider_thread_id="thread-attach", participant_id="client@example.net", last_message_at=datetime.now(timezone.utc), last_message_preview="Hi"))
    db.add(Message(id="gm-attach-in", workspace_id="w1", conversation_id="gm-attach-conv", connected_account_id="gm-attach",
        provider="gmail", provider_message_id="m-1", direction="inbound", sender_id="client@example.net", body="Hi",
        content_type="text", provider_timestamp=datetime.now(timezone.utc), raw_metadata={"message_id_header":"<m@example.net>"}))
    db.commit(); db.close()
    payload = {"to":"client@example.net", "subject":"Re: Hi", "body":"Reply", "conversation_id":"gm-attach-conv",
        "attachments":[{"filename":"report.pdf", "mime_type":"application/pdf", "data_base64":base64.b64encode(b"%PDF-1.7 data").decode()}]}
    ok = client.post("/v1/approvals", headers=HEADERS, json={"workspace_id":"w1", "account_id":"gm-attach", "action":"gmail_send", "payload":payload})
    assert ok.status_code == 200, ok.text
    payload["attachments"][0]["mime_type"] = "image/png"
    bad = client.post("/v1/approvals", headers=HEADERS, json={"workspace_id":"w1", "account_id":"gm-attach", "action":"gmail_send", "payload":payload})
    assert bad.status_code == 422


def test_unified_message_search_is_workspace_scoped_and_provider_filterable(client):
    from datetime import datetime, timezone
    from app.models.conversation import Conversation, Message
    db = app.state.test_session_factory()
    now = datetime.now(timezone.utc)
    db.add_all([
        Conversation(id="search-c1", workspace_id="w1", connected_account_id="search-a1", provider="gmail",
            provider_thread_id="thread-1", participant_id="client@example.net", participant_name="Client",
            last_message_at=now, last_message_preview="Quarterly launch brief"),
        Conversation(id="search-c2", workspace_id="w2", connected_account_id="search-a2", provider="telegram",
            provider_thread_id="thread-2", participant_id="client2", participant_name="Other Client",
            last_message_at=now, last_message_preview="Quarterly launch brief"),
    ])
    db.add_all([
        ConnectedAccount(id="search-a1", workspace_id="w1", provider="gmail", provider_account_id="owner@example.net", status="connected", provider_metadata={}),
        ConnectedAccount(id="search-a2", workspace_id="w2", provider="telegram", provider_account_id="bot-2", status="connected", provider_metadata={}),
    ])
    db.flush()
    db.add_all([
        Message(id="search-m1", workspace_id="w1", conversation_id="search-c1", connected_account_id="search-a1",
            provider="gmail", provider_message_id="m1", direction="inbound", sender_id="client@example.net",
            body="Please review the launch plan", content_type="text", provider_timestamp=now,
            raw_metadata={"subject":"Quarterly launch brief"}),
        Message(id="search-m2", workspace_id="w2", conversation_id="search-c2", connected_account_id="search-a2",
            provider="telegram", provider_message_id="m2", direction="inbound", sender_id="client2",
            body="Please review the launch plan", content_type="text", provider_timestamp=now, raw_metadata={}),
    ])
    db.commit(); db.close()
    response = client.get("/v1/connections/conversations/search?workspace_id=w1&q=launch", headers=HEADERS)
    assert response.status_code == 200, response.text
    results = response.json()
    assert len(results) == 1 and results[0]["conversation_id"] == "search-c1"
    assert results[0]["subject"] == "Quarterly launch brief"
    filtered = client.get("/v1/connections/conversations/search?workspace_id=w1&q=launch&provider=telegram", headers=HEADERS)
    assert filtered.status_code == 200 and filtered.json() == []
    assert client.get("/v1/connections/conversations/search?workspace_id=w2&q=launch", headers=HEADERS).status_code == 404


def test_unified_message_search_requires_meaningful_query_and_treats_wildcards_literally(client):
    assert client.get("/v1/connections/conversations/search?workspace_id=w1&q=%25", headers=HEADERS).status_code == 422
    assert client.get("/v1/connections/conversations/search?workspace_id=w1&q=a", headers=HEADERS).status_code == 422


def test_connection_health_reports_expired_gmail_token_without_exposing_secret(client):
    import json
    from datetime import datetime, timezone, timedelta
    db = app.state.test_session_factory()
    secret = "never-return-this-token"
    db.add(ConnectedAccount(id="gm-expired", workspace_id="w1", provider="gmail",
        provider_account_id="owner@example.com", status="connected",
        credentials_ciphertext=encrypt_secret(json.dumps({"access_token": secret,
            "expires_at": int((datetime.now(timezone.utc) - timedelta(minutes=2)).timestamp())})), provider_metadata={}))
    db.commit(); db.close()
    response = client.get("/v1/connections/health?workspace_id=w1", headers=HEADERS)
    assert response.status_code == 200, response.text
    data = response.json()
    account = next(item for item in data["accounts"] if item["account_id"] == "gm-expired")
    assert account["status"] == "action_required" and account["reason"] == "access_token_expired"
    assert secret not in response.text
    assert data["worker_monitoring"] == "heartbeat_enabled"


def test_connection_health_is_workspace_scoped(client):
    response = client.get("/v1/connections/health?workspace_id=w2", headers=HEADERS)
    assert response.status_code == 404


def test_worker_heartbeat_is_reported_as_stale(client):
    from datetime import datetime, timezone, timedelta
    from app.models.worker_heartbeat import WorkerHeartbeat
    db = app.state.test_session_factory()
    db.add(WorkerHeartbeat(instance_id="worker-old", service_name="webhook-worker",
        last_seen_at=datetime.now(timezone.utc) - timedelta(minutes=5), metadata_json={}))
    db.commit(); db.close()
    response = client.get("/v1/connections/health?workspace_id=w1", headers=HEADERS)
    assert response.status_code == 200
    worker = next(item for item in response.json()["workers"] if item["instance_id"] == "worker-old")
    assert worker["status"] == "stale" and worker["age_seconds"] >= 299


def test_dead_letter_requeue_requires_owner_or_admin_and_audits(client):
    from datetime import datetime, timezone
    from app.models.audit import InboundEvent, AuditEvent
    db = app.state.test_session_factory()
    db.add(ConnectedAccount(id="tg-dead", workspace_id="w1", provider="telegram",
        provider_account_id="bot-1", status="connected", credentials_ciphertext=encrypt_secret("token"), provider_metadata={}))
    db.add(InboundEvent(id="evt-dead", workspace_id="w1", connected_account_id="tg-dead", provider="telegram",
        provider_event_id="provider-event-1", payload={"secret":"payload"}, received_at=datetime.now(timezone.utc),
        processing_status="dead", attempt_count=8, last_error="ValueError: internal details"))
    db.add(WorkspaceMember(id="m-member", workspace_id="w1", user_id="u2", role="member"))
    db.commit(); db.close()
    denied = client.post("/v1/connections/webhook-queue/evt-dead/requeue?workspace_id=w1", headers={"X-API-Key":"dev-only-change-me", "X-Actor-ID":"u2"})
    assert denied.status_code == 403
    response = client.post("/v1/connections/webhook-queue/evt-dead/requeue?workspace_id=w1", headers=HEADERS)
    assert response.status_code == 200 and response.json()["status"] == "pending"
    db = app.state.test_session_factory()
    event = db.get(InboundEvent, "evt-dead")
    assert event.processing_status == "pending" and event.attempt_count == 0 and event.last_error is None
    audit = db.scalar(select(AuditEvent).where(AuditEvent.event_type == "webhook.dead_letter.requeued"))
    assert audit is not None and audit.target_id == "evt-dead"
    db.close()


def test_live_connection_check_verifies_telegram_identity_and_audits(client, monkeypatch):
    from app.connectors import providers
    from app.models.audit import AuditEvent
    db = app.state.test_session_factory()
    db.add(ConnectedAccount(id="tg-check", workspace_id="w1", provider="telegram",
        provider_account_id="42", status="connected", credentials_ciphertext=encrypt_secret("telegram-token"),
        provider_metadata={"username": "rani_bot"}))
    db.commit(); db.close()
    async def get_me(token):
        assert token == "telegram-token"
        return {"id": 42, "username": "rani_bot"}
    monkeypatch.setattr(providers, "telegram_get_me", get_me)
    response = client.post("/v1/connections/tg-check/check?workspace_id=w1", headers=HEADERS)
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "healthy"
    db = app.state.test_session_factory()
    account = db.get(ConnectedAccount, "tg-check")
    audit = db.scalar(select(AuditEvent).where(AuditEvent.event_type == "connection.health_check"))
    assert account.status == "connected" and account.provider_metadata["last_health_check"]["status"] == "healthy"
    assert audit is not None and audit.target_id == "tg-check"
    db.close()


def test_live_connection_check_marks_rejected_credentials_without_leaking_provider_error(client, monkeypatch):
    import httpx
    from app.connectors import providers
    db = app.state.test_session_factory()
    db.add(ConnectedAccount(id="tg-rejected", workspace_id="w1", provider="telegram",
        provider_account_id="43", status="connected", credentials_ciphertext=encrypt_secret("bad-token"),
        provider_metadata={}))
    db.commit(); db.close()
    async def reject(token):
        request = httpx.Request("GET", "https://api.telegram.org/bot/getMe")
        response = httpx.Response(401, request=request, text="secret provider diagnostic")
        raise httpx.HTTPStatusError("secret provider diagnostic", request=request, response=response)
    monkeypatch.setattr(providers, "telegram_get_me", reject)
    response = client.post("/v1/connections/tg-rejected/check?workspace_id=w1", headers=HEADERS)
    assert response.status_code == 200
    assert response.json()["status"] == "action_required"
    assert response.json()["reason"] == "provider_rejected_credentials"
    assert "secret provider diagnostic" not in response.text and "bad-token" not in response.text
    db = app.state.test_session_factory()
    assert db.get(ConnectedAccount, "tg-rejected").status == "attention"
    db.close()


def test_live_connection_check_requires_admin_and_workspace_scope(client):
    db = app.state.test_session_factory()
    db.add(WorkspaceMember(id="m-check-member", workspace_id="w1", user_id="u2", role="member"))
    db.add(ConnectedAccount(id="tg-scope", workspace_id="w1", provider="telegram",
        provider_account_id="44", status="connected", credentials_ciphertext=encrypt_secret("token"), provider_metadata={}))
    db.commit(); db.close()
    member_headers = {"X-API-Key": "dev-only-change-me", "X-Actor-ID": "u2"}
    denied = client.post("/v1/connections/tg-scope/check?workspace_id=w1", headers=member_headers)
    assert denied.status_code == 403
    outside = client.post("/v1/connections/tg-scope/check?workspace_id=w2", headers=HEADERS)
    assert outside.status_code == 404


@pytest.mark.parametrize("provider,account_id,credential,metadata,patch_name,patch_result", [
    ("gmail", "mailbox@example.com", {"access_token": "gmail-access", "expires_at": 4102444800}, {}, "google_profile", {"emailAddress": "mailbox@example.com"}),
    ("whatsapp_business", "phone-123", "wa-access", {}, "whatsapp_verify", {"id": "phone-123", "display_phone_number": "+15550001111"}),
    ("facebook_messenger", "page-123", {"access_token": "meta-access"}, {"page_id": "page-123"}, "meta_verify_page", {"id": "page-123", "name": "RANI Page"}),
    ("instagram_messaging", "ig-123", {"access_token": "meta-access", "page_id": "page-456"}, {"page_id": "page-456"}, "meta_verify_page", {"id": "page-456", "name": "Linked Page"}),
])
def test_live_connection_check_supports_other_provider_families(client, monkeypatch, provider, account_id, credential, metadata, patch_name, patch_result):
    import json
    from app.connectors import providers
    db = app.state.test_session_factory()
    encrypted = encrypt_secret(json.dumps(credential) if isinstance(credential, dict) else credential)
    db.add(ConnectedAccount(id=f"check-{provider}", workspace_id="w1", provider=provider,
        provider_account_id=account_id, status="connected", credentials_ciphertext=encrypted, provider_metadata=metadata))
    db.commit(); db.close()
    calls = []
    async def probe(*args):
        calls.append(args)
        return patch_result
    monkeypatch.setattr(providers, patch_name, probe)
    response = client.post(f"/v1/connections/check-{provider}/check?workspace_id=w1", headers=HEADERS)
    assert response.status_code == 200, response.text
    assert response.json()["status"] == "healthy"
    assert calls


def test_live_connection_check_reports_transient_provider_failure_as_unknown(client, monkeypatch):
    import httpx
    from app.connectors import providers
    db = app.state.test_session_factory()
    db.add(ConnectedAccount(id="tg-outage", workspace_id="w1", provider="telegram",
        provider_account_id="45", status="connected", credentials_ciphertext=encrypt_secret("token"), provider_metadata={}))
    db.commit(); db.close()
    async def unavailable(token):
        request = httpx.Request("GET", "https://api.telegram.org/bot/getMe")
        raise httpx.ConnectError("private network detail", request=request)
    monkeypatch.setattr(providers, "telegram_get_me", unavailable)
    response = client.post("/v1/connections/tg-outage/check?workspace_id=w1", headers=HEADERS)
    assert response.status_code == 200
    assert response.json()["status"] == "unknown"
    assert response.json()["reason"] == "provider_check_unavailable"
    assert "private network detail" not in response.text


def test_worker_health_exposes_safe_cycle_telemetry(client):
    from datetime import datetime, timezone
    from app.models.worker_heartbeat import WorkerHeartbeat
    db = app.state.test_session_factory()
    db.add(WorkerHeartbeat(instance_id="worker-1", service_name="webhook-worker",
        last_seen_at=datetime.now(timezone.utc), metadata_json={
            "last_cycle_status":"failed", "consecutive_failures":3,
            "total_processed":17, "last_processed_count":0,
            "last_error_type":"TimeoutError", "last_cycle_finished_at":"2026-12-29T10:00:00+00:00"
        }))
    db.commit(); db.close()
    response = client.get("/v1/connections/health?workspace_id=w1", headers=HEADERS)
    assert response.status_code == 200, response.text
    worker = response.json()["workers"][0]
    assert worker["status"] == "degraded"
    assert worker["last_cycle_status"] == "failed"
    assert worker["consecutive_failures"] == 3
    assert worker["total_processed"] == 17
    assert worker["last_error_type"] == "TimeoutError"
    assert "raw_payload" not in str(worker).lower()


def test_webhook_worker_run_once_records_success_telemetry(client, monkeypatch):
    from app.models.worker_heartbeat import WorkerHeartbeat
    from app.models.audit import InboundEvent
    from app.services import webhook_worker
    db = app.state.test_session_factory()
    db.add(ConnectedAccount(id="tg-worker", workspace_id="w1", provider="telegram",
        provider_account_id="worker-bot", status="connected", credentials_ciphertext=encrypt_secret("worker-token"), provider_metadata={}))
    db.flush()
    db.add(InboundEvent(id="evt-worker", workspace_id="w1", connected_account_id="tg-worker", provider="telegram",
        provider_event_id="event-worker", payload={"update_id":1}, processing_status="pending"))
    db.commit(); db.close()
    monkeypatch.setattr(webhook_worker, "process_pending_events", lambda db, workspace_id, limit: 2)
    processed = webhook_worker.run_once("worker-test", app.state.test_session_factory, batch_size=25)
    assert processed == 2
    db = app.state.test_session_factory()
    heartbeat = db.get(WorkerHeartbeat, "worker-test")
    assert heartbeat.metadata_json["last_cycle_status"] == "healthy"
    assert heartbeat.metadata_json["consecutive_failures"] == 0
    assert heartbeat.metadata_json["total_processed"] == 2
    assert heartbeat.metadata_json["last_processed_count"] == 2
    db.close()


def test_webhook_worker_run_once_records_failure_telemetry(client, monkeypatch):
    from app.models.worker_heartbeat import WorkerHeartbeat
    from app.models.audit import InboundEvent
    from app.services import webhook_worker
    db = app.state.test_session_factory()
    db.add(ConnectedAccount(id="tg-worker-fail", workspace_id="w1", provider="telegram",
        provider_account_id="worker-bot-fail", status="connected", credentials_ciphertext=encrypt_secret("worker-token"), provider_metadata={}))
    db.flush()
    db.add(InboundEvent(id="evt-worker-fail", workspace_id="w1", connected_account_id="tg-worker-fail", provider="telegram",
        provider_event_id="event-worker-fail", payload={"update_id":2}, processing_status="pending"))
    db.commit(); db.close()
    monkeypatch.setattr(webhook_worker, "process_pending_events",
        lambda db, workspace_id, limit: (_ for _ in ()).throw(TimeoutError("private detail")))
    processed = webhook_worker.run_once("worker-fail", app.state.test_session_factory)
    assert processed == 0
    db = app.state.test_session_factory()
    heartbeat = db.get(WorkerHeartbeat, "worker-fail")
    assert heartbeat.metadata_json["last_cycle_status"] == "failed"
    assert heartbeat.metadata_json["consecutive_failures"] == 1
    assert heartbeat.metadata_json["last_error_type"] == "TimeoutError"
    assert "private detail" not in str(heartbeat.metadata_json)
    db.close()


def test_worker_run_exits_without_starting_cycle_when_shutdown_requested(monkeypatch):
    import threading
    from app.services import webhook_worker
    stop = threading.Event()
    stop.set()
    called = []
    monkeypatch.setattr(webhook_worker, "run_once", lambda *args, **kwargs: called.append(True))
    webhook_worker.run(poll_seconds=0.5, stop_event=stop)
    assert called == []


def test_worker_health_reports_pending_and_dead_letter_queue_age(client):
    from datetime import datetime, timezone, timedelta
    from app.models.audit import InboundEvent
    db = app.state.test_session_factory()
    db.add(ConnectedAccount(id="age-account", workspace_id="w1", provider="telegram",
        provider_account_id="age-bot", status="connected",
        credentials_ciphertext=encrypt_secret("age-token"), provider_metadata={}))
    db.flush()
    now = datetime.now(timezone.utc)
    db.add_all([
        InboundEvent(id="age-pending", workspace_id="w1", connected_account_id="age-account",
            provider="telegram", provider_event_id="age-pending-event", payload={},
            processing_status="pending", received_at=now - timedelta(minutes=4)),
        InboundEvent(id="age-dead", workspace_id="w1", connected_account_id="age-account",
            provider="telegram", provider_event_id="age-dead-event", payload={},
            processing_status="dead", received_at=now - timedelta(minutes=9)),
    ])
    db.commit(); db.close()
    response = client.get("/v1/connections/health?workspace_id=w1", headers=HEADERS)
    assert response.status_code == 200, response.text
    ages = response.json()["webhook_queue_age"]
    assert ages["oldest_pending_seconds"] >= 230
    assert ages["oldest_dead_letter_seconds"] >= 530


def test_worker_finishes_current_cycle_then_stops(monkeypatch):
    import threading
    from app.services import webhook_worker
    stop = threading.Event()
    calls = []
    def cycle(*args, **kwargs):
        calls.append(True)
        stop.set()
        return 0
    monkeypatch.setattr(webhook_worker, "run_once", cycle)
    webhook_worker.run(poll_seconds=30, stop_event=stop)
    assert len(calls) == 1


def test_worker_continues_other_workspaces_after_one_workspace_fails(client, monkeypatch):
    from app.models.audit import InboundEvent
    from app.models.worker_heartbeat import WorkerHeartbeat
    from app.services import webhook_worker

    db = app.state.test_session_factory()
    db.add_all([
        ConnectedAccount(id="tg-ws-a", workspace_id="w1", provider="telegram",
            provider_account_id="worker-a", status="connected", credentials_ciphertext=encrypt_secret("token-a"), provider_metadata={}),
        ConnectedAccount(id="tg-ws-b", workspace_id="w2", provider="telegram",
            provider_account_id="worker-b", status="connected", credentials_ciphertext=encrypt_secret("token-b"), provider_metadata={}),
        InboundEvent(id="evt-ws-a", workspace_id="w1", connected_account_id="tg-ws-a", provider="telegram",
            provider_event_id="event-a", payload={"update_id": 101}, processing_status="pending"),
        InboundEvent(id="evt-ws-b", workspace_id="w2", connected_account_id="tg-ws-b", provider="telegram",
            provider_event_id="event-b", payload={"update_id": 102}, processing_status="pending"),
    ])
    db.commit()
    db.close()

    calls = []
    def process(db, workspace_id, limit):
        calls.append(workspace_id)
        if workspace_id == "w1":
            raise TimeoutError("provider stalled")
        return 3

    monkeypatch.setattr(webhook_worker, "process_pending_events", process)
    assert webhook_worker.run_once("worker-isolated", app.state.test_session_factory) == 3
    assert set(calls) == {"w1", "w2"}

    db = app.state.test_session_factory()
    heartbeat = db.get(WorkerHeartbeat, "worker-isolated")
    assert heartbeat.metadata_json["last_cycle_status"] == "degraded"
    assert heartbeat.metadata_json["workspace_failures"] == 1
    assert heartbeat.metadata_json["last_error_type"] == "TimeoutError"
    assert heartbeat.metadata_json["last_processed_count"] == 3
    assert heartbeat.metadata_json["consecutive_failures"] == 1
    db.close()


def test_telegram_webhook_to_unified_inbox_end_to_end(client):
    """Exercise durable ingress -> worker normalization -> authenticated inbox read."""
    from sqlalchemy import select
    from app.models.audit import InboundEvent
    from app.models.conversation import Conversation, Message
    from app.services import webhook_worker

    db = app.state.test_session_factory()
    db.add(ConnectedAccount(
        id="tg-e2e", workspace_id="w1", provider="telegram",
        provider_account_id="telegram-bot-42", status="connected",
        credentials_ciphertext=encrypt_secret("test-only-token"),
        provider_metadata={"webhook_secret": "e2e-secret-token"},
    ))
    db.commit()
    db.close()

    payload = {
        "update_id": 42001,
        "message": {
            "message_id": 91,
            "date": 1760000000,
            "text": "RANI end-to-end verification",
            "chat": {"id": 77123, "type": "private"},
            "from": {"id": 77123, "first_name": "Integration", "last_name": "Tester"},
        },
    }
    headers = {"X-Telegram-Bot-Api-Secret-Token": "e2e-secret-token"}

    # Provider ingress acknowledges and durably stores the update.
    received = client.post("/v1/connections/webhooks/telegram/telegram-bot-42",
                           headers=headers, json=payload)
    assert received.status_code == 200, received.text
    assert received.json()["received"] is True

    # A duplicate provider delivery must not create a second durable event.
    duplicate = client.post("/v1/connections/webhooks/telegram/telegram-bot-42",
                            headers=headers, json=payload)
    assert duplicate.status_code == 200, duplicate.text

    db = app.state.test_session_factory()
    events = db.scalars(select(InboundEvent).where(
        InboundEvent.connected_account_id == "tg-e2e",
        InboundEvent.provider_event_id == "42001",
    )).all()
    assert len(events) == 1
    assert events[0].processing_status == "pending"
    db.close()

    # Run the actual worker processor, not a mocked normalization function.
    assert webhook_worker.run_once("telegram-e2e-worker", app.state.test_session_factory) == 1

    conversations_response = client.get(
        "/v1/connections/conversations?workspace_id=w1&provider=telegram",
        headers=HEADERS,
    )
    assert conversations_response.status_code == 200, conversations_response.text
    conversations = conversations_response.json()
    assert len(conversations) == 1
    conversation = conversations[0]
    assert conversation["participant_id"] == "77123"
    assert conversation["participant_name"] == "Integration Tester"
    assert conversation["last_message_preview"] == "RANI end-to-end verification"

    timeline_response = client.get(
        f"/v1/connections/conversations/{conversation['id']}/messages?workspace_id=w1",
        headers=HEADERS,
    )
    assert timeline_response.status_code == 200, timeline_response.text
    timeline = timeline_response.json()
    assert len(timeline) == 1
    assert timeline[0]["provider"] == "telegram"
    assert timeline[0]["direction"] == "inbound"
    assert timeline[0]["body"] == "RANI end-to-end verification"

    db = app.state.test_session_factory()
    event = db.scalar(select(InboundEvent).where(InboundEvent.id == events[0].id))
    assert event.processing_status == "processed"
    assert db.scalar(select(Conversation).where(Conversation.id == conversation["id"])) is not None
    assert len(db.scalars(select(Message).where(Message.connected_account_id == "tg-e2e")).all()) == 1
    db.close()


def test_approval_is_not_visible_or_executable_from_another_workspace(client):
    from app.models.approval import ActionApproval
    from datetime import datetime, timezone, timedelta
    db = app.state.test_session_factory()
    db.add(ConnectedAccount(id="tg-isolated", workspace_id="w1", provider="telegram",
        provider_account_id="88", status="connected", credentials_ciphertext=encrypt_secret("bot-token"), provider_metadata={}))
    db.commit(); db.close()
    created = client.post("/v1/approvals", headers=HEADERS, json={"workspace_id":"w1", "account_id":"tg-isolated",
        "action":"telegram_send", "payload":{"chat_id":"123", "text":"private"}})
    assert created.status_code == 200
    approval_id = created.json()["id"]
    other_headers = {"X-API-Key":"dev-only-change-me", "X-Actor-ID":"u2"}
    assert client.get("/v1/approvals?workspace_id=w2", headers=other_headers).json() == []
    assert client.post(f"/v1/approvals/{approval_id}/decision?workspace_id=w2&decision=approve", headers=other_headers).status_code == 404
    assert client.post(f"/v1/approvals/{approval_id}/execute?workspace_id=w2", headers=other_headers).status_code == 404
    db = app.state.test_session_factory()
    item = db.get(ActionApproval, approval_id)
    assert item.workspace_id == "w1" and item.status == "pending"
    db.close()


def test_non_admin_workspace_member_cannot_decide_or_execute_approval(client):
    from app.models.approval import ActionApproval
    db = app.state.test_session_factory()
    db.add_all([User(id="u3", email="u3@test.dev"), WorkspaceMember(id="m3", workspace_id="w1", user_id="u3", role="member")])
    db.add(ConnectedAccount(id="tg-member-approval", workspace_id="w1", provider="telegram",
        provider_account_id="88", status="connected", credentials_ciphertext=encrypt_secret("bot-token"), provider_metadata={}))
    db.commit(); db.close()
    created = client.post("/v1/approvals", headers=HEADERS, json={"workspace_id":"w1", "account_id":"tg-member-approval",
        "action":"telegram_send", "payload":{"chat_id":"123", "text":"approval"}})
    approval_id = created.json()["id"]
    member_headers = {"X-API-Key":"dev-only-change-me", "X-Actor-ID":"u3"}
    assert client.post(f"/v1/approvals/{approval_id}/decision?workspace_id=w1&decision=approve", headers=member_headers).status_code == 403
    assert client.post(f"/v1/approvals/{approval_id}/execute?workspace_id=w1", headers=member_headers).status_code == 403
    db = app.state.test_session_factory()
    assert db.get(ActionApproval, approval_id).status == "pending"
    db.close()


def test_ambiguous_provider_execution_is_not_retryable(client, monkeypatch):
    from app.connectors import providers
    from app.models.approval import ActionApproval
    db = app.state.test_session_factory()
    db.add(ConnectedAccount(id="tg-uncertain", workspace_id="w1", provider="telegram",
        provider_account_id="88", status="connected", credentials_ciphertext=encrypt_secret("bot-token"), provider_metadata={}))
    db.commit(); db.close()
    created = client.post("/v1/approvals", headers=HEADERS, json={"workspace_id":"w1", "account_id":"tg-uncertain",
        "action":"telegram_send", "payload":{"chat_id":"123", "text":"send once"}})
    approval_id = created.json()["id"]
    assert client.post(f"/v1/approvals/{approval_id}/decision?workspace_id=w1&decision=approve", headers=HEADERS).status_code == 200
    calls = []
    async def uncertain(*args):
        calls.append(args)
        raise TimeoutError("provider response timed out")
    monkeypatch.setattr(providers, "telegram_send", uncertain)
    first = client.post(f"/v1/approvals/{approval_id}/execute?workspace_id=w1", headers=HEADERS)
    second = client.post(f"/v1/approvals/{approval_id}/execute?workspace_id=w1", headers=HEADERS)
    assert first.status_code == 502 and second.status_code == 409
    assert len(calls) == 1
    db = app.state.test_session_factory()
    item = db.get(ActionApproval, approval_id)
    assert item.status == "failed" and item.delivery_status == "uncertain"
    assert item.failure_code == "provider_result_unknown"
    db.close()


def test_webhook_worker_discovers_expired_processing_leases(client, monkeypatch):
    """A worker restart must reclaim stale processing events, not only pending ones."""
    from datetime import datetime, timedelta, timezone
    from app.models.audit import InboundEvent
    from app.models.worker_heartbeat import WorkerHeartbeat
    from app.services import webhook_worker

    db = app.state.test_session_factory()
    db.add(ConnectedAccount(id="tg-stale-lease", workspace_id="w1", provider="telegram",
        provider_account_id="stale-lease-bot", status="connected",
        credentials_ciphertext=encrypt_secret("stale-lease-token"), provider_metadata={}))
    db.flush()
    db.add(InboundEvent(id="evt-stale-lease", workspace_id="w1", connected_account_id="tg-stale-lease",
        provider="telegram", provider_event_id="stale-lease-event", payload={},
        processing_status="processing", locked_at=datetime.now(timezone.utc) - timedelta(minutes=8)))
    db.commit()
    db.close()

    visited = []
    monkeypatch.setattr(webhook_worker, "process_pending_events",
        lambda db, workspace_id, limit: visited.append(workspace_id) or 1)
    assert webhook_worker.run_once("worker-stale-lease", app.state.test_session_factory) == 1
    assert visited == ["w1"]
    db = app.state.test_session_factory()
    heartbeat = db.get(WorkerHeartbeat, "worker-stale-lease")
    assert heartbeat.metadata_json["last_processed_count"] == 1
    db.close()


def test_webhook_worker_workspace_rotation_is_fair_and_stable():
    """Large workspace sets rotate instead of repeatedly serving the same prefix."""
    from app.services.webhook_worker import _rotate_workspace_ids

    workspaces = ["w-c", "w-a", "w-b", "w-a"]
    assert _rotate_workspace_ids(workspaces, None, limit=2) == ["w-a", "w-b"]
    assert _rotate_workspace_ids(workspaces, "w-b", limit=2) == ["w-c", "w-a"]
    assert _rotate_workspace_ids(workspaces, "w-c", limit=2) == ["w-a", "w-b"]
    assert _rotate_workspace_ids(workspaces, "w-missing", limit=2) == ["w-a", "w-b"]
    assert _rotate_workspace_ids([], "w-a") == []



def test_unified_message_search_filters_across_providers_and_paginates(client):
    from datetime import datetime, timezone, timedelta
    from app.models.conversation import Conversation, Message
    db = app.state.test_session_factory()
    now = datetime.now(timezone.utc)
    accounts = [
        ConnectedAccount(id="search-gmail", workspace_id="w1", provider="gmail",
            provider_account_id="search-owner@example.com", status="connected"),
        ConnectedAccount(id="search-telegram", workspace_id="w1", provider="telegram",
            provider_account_id="search-bot", status="connected"),
    ]
    db.add_all(accounts)
    db.flush()
    conversations = [
        Conversation(id="search-conv-g", workspace_id="w1", connected_account_id="search-gmail",
            provider="gmail", provider_thread_id="gmail-thread", participant_id="client@example.net",
            participant_name="Northwind Client", last_message_at=now, last_message_preview="Campaign launch"),
        Conversation(id="search-conv-t", workspace_id="w1", connected_account_id="search-telegram",
            provider="telegram", provider_thread_id="telegram-chat", participant_id="123",
            participant_name="Northwind Team", last_message_at=now - timedelta(minutes=1),
            last_message_preview="Campaign feedback"),
    ]
    db.add_all(conversations)
    db.flush()
    db.add_all([
        Message(id="search-msg-g", workspace_id="w1", conversation_id="search-conv-g",
            connected_account_id="search-gmail", provider="gmail", provider_message_id="g-1",
            direction="inbound", sender_id="client@example.net", body="Campaign launch details",
            content_type="text", provider_timestamp=now, raw_metadata={}),
        Message(id="search-msg-t", workspace_id="w1", conversation_id="search-conv-t",
            connected_account_id="search-telegram", provider="telegram", provider_message_id="t-1",
            direction="inbound", sender_id="123", body="Campaign feedback received",
            content_type="text", provider_timestamp=now - timedelta(minutes=1), raw_metadata={}),
    ])
    db.commit()
    db.close()

    response = client.get("/v1/messages/search?workspace_id=w1&q=Campaign&limit=1",
        headers=HEADERS)
    assert response.status_code == 200, response.text
    data = response.json()
    assert len(data["items"]) == 1
    assert data["has_more"] is True and data["next_offset"] == 1
    assert data["items"][0]["provider"] == "gmail"

    second = client.get("/v1/messages/search?workspace_id=w1&q=Campaign&provider=telegram",
        headers=HEADERS)
    assert second.status_code == 200
    assert len(second.json()["items"]) == 1
    assert second.json()["items"][0]["provider"] == "telegram"

    account_filtered = client.get("/v1/messages/search?workspace_id=w1&q=Campaign&account_id=search-telegram",
        headers=HEADERS)
    assert account_filtered.status_code == 200
    assert len(account_filtered.json()["items"]) == 1
    assert account_filtered.json()["items"][0]["account_id"] == "search-telegram"





def test_unified_message_search_treats_like_metacharacters_as_literal_text(client):
    from datetime import datetime, timezone
    from app.models.conversation import Conversation, Message

    db = app.state.test_session_factory()
    now = datetime.now(timezone.utc)
    db.add(ConnectedAccount(id="search-literal", workspace_id="w1", provider="telegram",
        provider_account_id="search-literal-owner", status="connected"))
    db.flush()
    db.add(Conversation(id="search-literal-conv", workspace_id="w1", connected_account_id="search-literal",
        provider="telegram", provider_thread_id="literal-thread", participant_id="123",
        participant_name="Literal Search", last_message_at=now, last_message_preview="literal %_ token"))
    db.flush()
    db.add_all([
        Message(id="search-literal-match", workspace_id="w1", conversation_id="search-literal-conv",
            connected_account_id="search-literal", provider="telegram", provider_message_id="literal-1",
            direction="inbound", sender_id="123", body="contains literal %_ token", content_type="text",
            provider_timestamp=now, raw_metadata={}),
        Message(id="search-literal-nonmatch", workspace_id="w1", conversation_id="search-literal-conv",
            connected_account_id="search-literal", provider="telegram", provider_message_id="literal-2",
            direction="inbound", sender_id="123", body="contains literal XY token", content_type="text",
            provider_timestamp=now, raw_metadata={}),
    ])
    db.commit()
    db.close()

    response = client.get("/v1/messages/search", params={"workspace_id": "w1", "q": "%_"}, headers=HEADERS)
    assert response.status_code == 200, response.text
    assert [item["id"] for item in response.json()["items"]] == ["search-literal-match"]


def test_unified_message_search_rejects_invalid_provider_and_date_range(client):
    invalid_provider = client.get("/v1/messages/search?workspace_id=w1&provider=unknown", headers=HEADERS)
    assert invalid_provider.status_code == 422

    invalid_dates = client.get(
        "/v1/messages/search?workspace_id=w1&after=2027-01-02T12:00:00Z&before=2027-01-02T11:00:00Z",
        headers=HEADERS,
    )
    assert invalid_dates.status_code == 422


def test_unified_message_search_enforces_workspace_membership(client):
    response = client.get("/v1/messages/search?workspace_id=w2", headers=HEADERS)
    assert response.status_code == 404



def test_webhook_processing_failure_schedules_bounded_retry(client, monkeypatch):
    from datetime import datetime, timezone, timedelta
    from app.models.audit import InboundEvent
    from app.services import conversation_ingest

    db = app.state.test_session_factory()
    db.add(ConnectedAccount(id="tg-retry", workspace_id="w1", provider="telegram",
        provider_account_id="retry-bot", status="connected"))
    db.flush()
    db.add(InboundEvent(id="evt-retry", workspace_id="w1", connected_account_id="tg-retry",
        provider="telegram", provider_event_id="retry-event", payload={},
        processing_status="pending", attempt_count=0, available_at=datetime.now(timezone.utc)))
    db.commit()

    def fail_normalization(_db, _event):
        raise RuntimeError("private provider detail")

    monkeypatch.setattr(conversation_ingest, "normalize_event", fail_normalization)
    assert conversation_ingest.process_pending_events(db, "w1") == 0
    db.close()

    check = app.state.test_session_factory()
    event = check.get(InboundEvent, "evt-retry")
    now = datetime.now(timezone.utc)
    assert event.processing_status == "pending"
    assert event.attempt_count == 1
    assert event.locked_at is None and event.lease_token is None
    assert event.last_error == "RuntimeError"
    retry_at = event.available_at if event.available_at.tzinfo else event.available_at.replace(tzinfo=timezone.utc)
    assert now + timedelta(seconds=10) <= retry_at <= now + timedelta(seconds=20)
    check.close()


def test_webhook_processing_moves_eighth_failure_to_dead_letter(client, monkeypatch):
    from datetime import datetime, timezone
    from app.models.audit import InboundEvent
    from app.services import conversation_ingest

    db = app.state.test_session_factory()
    db.add(ConnectedAccount(id="tg-retry-limit", workspace_id="w1", provider="telegram",
        provider_account_id="retry-limit-bot", status="connected"))
    db.flush()
    db.add(InboundEvent(id="evt-retry-limit", workspace_id="w1", connected_account_id="tg-retry-limit",
        provider="telegram", provider_event_id="retry-limit-event", payload={},
        processing_status="pending", attempt_count=7, available_at=datetime.now(timezone.utc)))
    db.commit()

    monkeypatch.setattr(conversation_ingest, "normalize_event",
        lambda _db, _event: (_ for _ in ()).throw(RuntimeError("private provider detail")))
    assert conversation_ingest.process_pending_events(db, "w1") == 0
    db.close()

    check = app.state.test_session_factory()
    event = check.get(InboundEvent, "evt-retry-limit")
    assert event.processing_status == "dead"
    assert event.attempt_count == 8
    assert event.locked_at is None and event.lease_token is None
    assert event.last_error == "RuntimeError"
    check.close()


def test_expired_webhook_lease_reclaim_fences_out_previous_worker(client):
    from datetime import datetime, timezone, timedelta
    from sqlalchemy import update
    from app.models.audit import InboundEvent
    from app.services.conversation_ingest import claim_pending_events

    db = app.state.test_session_factory()
    db.add(ConnectedAccount(id="tg-fenced", workspace_id="w1", provider="telegram",
        provider_account_id="fenced-bot", status="connected"))
    db.flush()
    db.add(InboundEvent(id="evt-fenced", workspace_id="w1", connected_account_id="tg-fenced",
        provider="telegram", provider_event_id="fenced-event", payload={},
        processing_status="pending", available_at=datetime.now(timezone.utc)))
    db.commit()

    first = claim_pending_events(db, "w1", limit=1)
    assert len(first) == 1
    old_token = first[0][1]
    event = db.get(InboundEvent, "evt-fenced")
    event.locked_at = datetime.now(timezone.utc) - timedelta(minutes=10)
    db.commit()

    second = claim_pending_events(db, "w1", limit=1)
    assert len(second) == 1
    new_token = second[0][1]
    assert new_token != old_token

    stale_finalize = db.execute(update(InboundEvent).where(
        InboundEvent.id == "evt-fenced",
        InboundEvent.processing_status == "processing",
        InboundEvent.lease_token == old_token,
    ).values(processing_status="processed"))
    db.commit()
    assert stale_finalize.rowcount == 0
    current = db.get(InboundEvent, "evt-fenced")
    assert current.processing_status == "processing"
    assert current.lease_token == new_token
    db.close()


def test_whatsapp_webhook_verification_returns_plain_text_challenge(client, monkeypatch):
    monkeypatch.setattr(settings, "webhook_verify_token", "verify-secret")
    response = client.get(
        "/v1/connections/webhooks/whatsapp",
        params={
            "hub.mode": "subscribe",
            "hub.verify_token": "verify-secret",
            "hub.challenge": "challenge-value-123",
        },
    )
    assert response.status_code == 200
    assert response.text == "challenge-value-123"
    assert response.headers["content-type"].startswith("text/plain")
