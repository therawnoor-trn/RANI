"""Provider normalization regression tests for the shared message store."""
from datetime import datetime, timezone

from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.base import Base
from app.models.identity import User, Workspace, WorkspaceMember
from app.models.connected_account import ConnectedAccount
from app.models.audit import InboundEvent
from app.models.conversation import Conversation, Message
from app.services.conversation_ingest import normalize_event, normalize_gmail_message


def make_session():
    engine = create_engine(
        "sqlite://",
        connect_args={"check_same_thread": False},
        poolclass=StaticPool,
    )
    Base.metadata.create_all(engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    db = factory()
    db.add(User(id="ingest-user", email="ingest@example.test"))
    db.add(Workspace(id="ingest-workspace", name="Ingestion tests", kind="business"))
    db.flush()
    db.add(WorkspaceMember(
        id="ingest-member", workspace_id="ingest-workspace",
        user_id="ingest-user", role="owner",
    ))
    db.add(ConnectedAccount(
        id="telegram-account", workspace_id="ingest-workspace",
        provider="telegram", provider_account_id="telegram-bot",
        status="connected", provider_metadata={},
    ))
    db.add(ConnectedAccount(
        id="gmail-account", workspace_id="ingest-workspace",
        provider="gmail", provider_account_id="owner@example.test",
        status="connected", provider_metadata={},
    ))
    db.commit()
    return engine, factory


def test_telegram_event_normalization_is_idempotent_and_updates_preview():
    engine, factory = make_session()
    try:
        db = factory()
        event = InboundEvent(
            id="telegram-event", workspace_id="ingest-workspace",
            connected_account_id="telegram-account", provider="telegram",
            provider_event_id="update-1",
            payload={"message": {
                "message_id": 7, "date": 1760000000,
                "chat": {"id": 1234},
                "from": {"id": 5678, "first_name": "RANI", "last_name": "Tester"},
                "text": "First durable message",
            }},
        )
        db.add(event)
        db.flush()
        first = normalize_event(db, event)
        db.flush()
        second = normalize_event(db, event)
        db.commit()

        assert first is not None
        assert second.id == first.id
        messages = db.scalars(select(Message).where(
            Message.connected_account_id == "telegram-account"
        )).all()
        conversations = db.scalars(select(Conversation).where(
            Conversation.connected_account_id == "telegram-account"
        )).all()
        assert len(messages) == 1
        assert len(conversations) == 1
        assert messages[0].direction == "inbound"
        assert messages[0].sender_id == "5678"
        assert messages[0].sender_name == "RANI Tester"
        assert conversations[0].last_message_preview == "First durable message"
        db.close()
    finally:
        engine.dispose()


def test_gmail_normalization_preserves_thread_direction_and_headers():
    engine, factory = make_session()
    try:
        db = factory()
        account = db.get(ConnectedAccount, "gmail-account")
        payload = {
            "id": "gmail-message-1",
            "threadId": "gmail-thread-1",
            "internalDate": "1760000000000",
            "labelIds": ["INBOX"],
            "payload": {
                "mimeType": "text/plain",
                "headers": [
                    {"name": "From", "value": "Client Name <client@example.test>"},
                    {"name": "To", "value": "owner@example.test"},
                    {"name": "Subject", "value": "Project brief"},
                    {"name": "Message-ID", "value": "<brief-1@example.test>"},
                    {"name": "In-Reply-To", "value": "<previous@example.test>"},
                ],
                "body": {"data": "SGVsbG8gUkFOSS4="},
            },
        }
        first = normalize_gmail_message(db, account, payload)
        db.flush()
        second = normalize_gmail_message(db, account, payload)
        db.commit()

        assert first is not None
        assert second.id == first.id
        assert first.body == "Hello RANI."
        assert first.direction == "inbound"
        assert first.sender_id == "client@example.test"
        assert first.raw_metadata["subject"] == "Project brief"
        assert first.raw_metadata["message_id_header"] == "<brief-1@example.test>"
        assert first.raw_metadata["in_reply_to"] == "<previous@example.test>"
        assert first.raw_metadata["label_ids"] == ["INBOX"]
        assert first.conversation_id
        assert db.scalar(select(Conversation).where(
            Conversation.provider_thread_id == "gmail-thread-1"
        )) is not None
        db.close()
    finally:
        engine.dispose()
