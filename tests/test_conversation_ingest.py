from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.db.base import Base
from app.models.identity import User, Workspace, WorkspaceMember
from app.models.connected_account import ConnectedAccount
from app.models.audit import InboundEvent
from app.models.conversation import Conversation, Message
from app.services.conversation_ingest import normalize_event, process_pending_events


def setup_db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine, expire_on_commit=False)()
    session.add_all([User(id="u", email="u@test.dev"), Workspace(id="w", name="W", kind="business")])
    session.flush()
    session.add(WorkspaceMember(id="m", workspace_id="w", user_id="u", role="owner"))
    session.add(ConnectedAccount(id="a", workspace_id="w", provider="telegram", provider_account_id="42", status="connected", provider_metadata={}))
    session.commit()
    return engine, session


def test_telegram_event_normalizes_and_deduplicates():
    engine, db = setup_db()
    event = InboundEvent(id="e", workspace_id="w", connected_account_id="a", provider="telegram", provider_event_id="up-1",
        payload={"update_id": 1, "message": {"message_id": 7, "date": 1760000000, "text": "Hello RANI", "chat": {"id": 123, "type": "private"}, "from": {"id": 123, "first_name": "A"}}})
    db.add(event); db.flush()
    first = normalize_event(db, event); second = normalize_event(db, event); db.commit()
    assert first.id == second.id
    assert db.scalar(select(Conversation)).participant_name == "A"
    messages = db.scalars(select(Message)).all()
    assert len(messages) == 1 and messages[0].body == "Hello RANI"
    db.close(); engine.dispose()


def test_whatsapp_event_normalizes():
    engine, db = setup_db()
    account = db.get(ConnectedAccount, "a"); account.provider = "whatsapp_business"; account.provider_account_id = "phone-1"
    event = InboundEvent(id="e2", workspace_id="w", connected_account_id="a", provider="whatsapp_business", provider_event_id="wamid.1",
        payload={"id": "wamid.1", "from": "923001234567", "timestamp": "1760000000", "type": "text", "text": {"body": "Hi there"}})
    db.add(event); db.flush(); normalize_event(db, event); db.commit()
    message = db.scalar(select(Message))
    assert message.provider == "whatsapp_business" and message.body == "Hi there" and message.sender_id == "923001234567"
    db.close(); engine.dispose()


def test_pending_event_processor_is_idempotent():
    engine, db = setup_db()
    db.add(InboundEvent(id="e3", workspace_id="w", connected_account_id="a", provider="telegram", provider_event_id="up-3",
        payload={"update_id": 3, "message": {"message_id": 9, "date": 1760000000, "text": "queued", "chat": {"id": 123}, "from": {"id": 123}}}))
    db.commit()
    assert process_pending_events(db, "w") == 1
    assert db.get(InboundEvent, "e3").lease_token is None
    assert process_pending_events(db, "w") == 0  # completed events are not reprocessed
    assert len(db.scalars(select(Message)).all()) == 1
    db.close(); engine.dispose()


def test_gmail_message_normalizes_thread_and_direction():
    from app.services.conversation_ingest import normalize_gmail_message
    engine, db = setup_db()
    account = db.get(ConnectedAccount, "a")
    account.provider = "gmail"
    account.provider_account_id = "owner@example.com"
    inbound = {
        "id": "gmail-1", "threadId": "thread-1", "internalDate": "1760000000000",
        "labelIds": ["INBOX"],
        "payload": {"mimeType": "text/plain", "headers": [
            {"name": "From", "value": "Customer <customer@example.net>"},
            {"name": "To", "value": "owner@example.com"},
            {"name": "Subject", "value": "A project enquiry"},
            {"name": "Message-ID", "value": "<original-1@example.net>"},
            {"name": "References", "value": "<older-1@example.net>"}],
            "body": {"data": "SGVsbG8gUkFOSSAtIG5lZWQgdmlkZW8="}}
    }
    first = normalize_gmail_message(db, account, inbound)
    second = normalize_gmail_message(db, account, inbound)
    db.commit()
    assert first.id == second.id
    assert first.provider == "gmail" and first.direction == "inbound"
    assert first.sender_id == "customer@example.net"
    assert first.body == "Hello RANI - need video"
    assert db.scalar(select(Conversation)).provider_thread_id == "thread-1"
    assert first.raw_metadata["message_id_header"] == "<original-1@example.net>"
    assert first.raw_metadata["references"] == "<older-1@example.net>"
    assert len(db.scalars(select(Message)).all()) == 1
    db.close(); engine.dispose()


def test_gmail_sent_message_is_outbound_and_same_thread():
    from app.services.conversation_ingest import normalize_gmail_message
    engine, db = setup_db()
    account = db.get(ConnectedAccount, "a")
    account.provider = "gmail"
    account.provider_account_id = "owner@example.com"
    payload = {"id": "gmail-2", "threadId": "thread-2", "internalDate": "1760000001000",
        "payload": {"mimeType": "text/plain", "headers": [
            {"name": "From", "value": "owner@example.com"},
            {"name": "To", "value": "Customer <customer@example.net>"},
            {"name": "Subject", "value": "Re: Project"}],
            "body": {"data": "VGhhbmtz"}}}
    message = normalize_gmail_message(db, account, payload)
    db.commit()
    assert message.direction == "outbound"
    assert message.sender_id == "owner@example.com"
    assert db.scalar(select(Conversation)).participant_id == "customer@example.net"
    db.close(); engine.dispose()


def test_failed_webhook_is_scheduled_for_bounded_retry(monkeypatch):
    import app.services.conversation_ingest as ingest
    from datetime import datetime, timezone
    engine, db = setup_db()
    db.add(InboundEvent(id="retry-1", workspace_id="w", connected_account_id="a", provider="telegram",
        provider_event_id="retry-event", payload={"update_id": 5}))
    db.commit()
    def fail(_db, _event):
        raise ValueError("temporary parser failure")
    monkeypatch.setattr(ingest, "normalize_event", fail)
    assert ingest.process_pending_events(db, "w") == 0
    event = db.get(InboundEvent, "retry-1")
    assert event.processing_status == "pending"
    assert event.attempt_count == 1
    assert event.last_error == "ValueError"
    assert "temporary parser failure" not in (event.last_error or "")
    assert event.available_at.replace(tzinfo=timezone.utc) > datetime.now(timezone.utc)
    assert ingest.process_pending_events(db, "w") == 0  # backoff prevents hot-loop retries
    db.close(); engine.dispose()


def test_webhook_event_moves_to_dead_letter_after_eight_failures(monkeypatch):
    import app.services.conversation_ingest as ingest
    from datetime import datetime, timezone, timedelta
    engine, db = setup_db()
    event = InboundEvent(id="dead-1", workspace_id="w", connected_account_id="a", provider="telegram",
        provider_event_id="dead-event", payload={"update_id": 6}, attempt_count=7,
        available_at=datetime.now(timezone.utc) - timedelta(seconds=1))
    db.add(event); db.commit()
    monkeypatch.setattr(ingest, "normalize_event", lambda *_: (_ for _ in ()).throw(RuntimeError("permanent")))
    assert ingest.process_pending_events(db, "w") == 0
    event = db.get(InboundEvent, "dead-1")
    assert event.processing_status == "dead" and event.attempt_count == 8
    db.close(); engine.dispose()


def test_pending_batch_is_claimed_before_any_event_is_processed(monkeypatch):
    """A worker must atomically claim its whole batch before releasing row locks."""
    import app.services.conversation_ingest as ingest
    engine, db = setup_db()
    for index in range(3):
        db.add(InboundEvent(
            id=f"batch-{index}", workspace_id="w", connected_account_id="a",
            provider="telegram", provider_event_id=f"batch-event-{index}", payload={},
        ))
    db.commit()

    observed = []
    def inspect_claimed_batch(session, event):
        statuses = {
            row.id: row.processing_status
            for row in session.scalars(select(InboundEvent).where(InboundEvent.id.like("batch-%"))).all()
        }
        observed.append(statuses)
        return None

    monkeypatch.setattr(ingest, "normalize_event", inspect_claimed_batch)
    assert ingest.process_pending_events(db, "w", limit=3) == 3
    assert len(observed) == 3
    assert set(observed[0].values()) == {"processing"}
    assert all(row.processing_status == "processed" for row in db.scalars(
        select(InboundEvent).where(InboundEvent.id.like("batch-%"))).all())
    db.close(); engine.dispose()


def test_claim_pending_events_is_bounded_and_persists_lease():
    from app.services.conversation_ingest import claim_pending_events
    engine, db = setup_db()
    for index in range(4):
        db.add(InboundEvent(
            id=f"claim-{index}", workspace_id="w", connected_account_id="a",
            provider="telegram", provider_event_id=f"claim-event-{index}", payload={},
        ))
    db.commit()
    claimed = claim_pending_events(db, "w", limit=2)
    assert len(claimed) == 2
    assert all(event_id and token for event_id, token in claimed)
    rows = db.scalars(select(InboundEvent).where(InboundEvent.id.like("claim-%"))).all()
    assert sum(row.processing_status == "processing" for row in rows) == 2
    claimed_ids = {event_id for event_id, _ in claimed}
    assert all(row.attempt_count == 1 and row.lease_token for row in rows if row.id in claimed_ids)
    assert len(claim_pending_events(db, "w", limit=2)) == 2
    db.close(); engine.dispose()


def test_webhook_queue_partial_claim_indexes_exist():
    from sqlalchemy import inspect
    engine, db = setup_db()
    indexes = {item["name"]: item for item in inspect(engine).get_indexes("inbound_events")}
    assert "ix_inbound_events_pending_claim" in indexes
    assert "ix_inbound_events_stale_claim" in indexes
    db.close(); engine.dispose()



def test_stale_worker_cannot_process_reclaimed_lease(monkeypatch):
    import app.services.conversation_ingest as ingest
    engine, db = setup_db()
    event = InboundEvent(id="fenced-1", workspace_id="w", connected_account_id="a", provider="telegram",
        provider_event_id="fenced-event", payload={"update_id": 91}, processing_status="processing",
        lease_token="new-owner-token")
    db.add(event); db.commit()
    monkeypatch.setattr(ingest, "claim_pending_events", lambda *_args, **_kwargs: [("fenced-1", "stale-worker-token")])
    assert ingest.process_pending_events(db, "w") == 0
    stored = db.get(InboundEvent, "fenced-1")
    assert stored.processing_status == "processing"
    assert stored.lease_token == "new-owner-token"
    assert db.scalars(select(Message)).all() == []
    db.close(); engine.dispose()


def test_lease_reclaimed_during_processing_blocks_stale_finalization(monkeypatch):
    """The final conditional write must fence a lease reclaimed mid-handler."""
    import app.services.conversation_ingest as ingest
    from sqlalchemy import update
    engine, db = setup_db()
    event = InboundEvent(id="midflight-1", workspace_id="w", connected_account_id="a",
        provider="telegram", provider_event_id="midflight-event", payload={},
        processing_status="processing", lease_token="old-owner-token")
    db.add(event); db.commit()

    def reclaim_while_processing(session, _event):
        # Simulate a second worker reclaiming the row after the stale worker's
        # initial ownership check but before its final conditional update.
        session.execute(update(InboundEvent).where(InboundEvent.id == "midflight-1")
            .values(lease_token="new-owner-token"))
        session.commit()
        return None

    monkeypatch.setattr(ingest, "claim_pending_events",
        lambda *_args, **_kwargs: [("midflight-1", "old-owner-token")])
    monkeypatch.setattr(ingest, "normalize_event", reclaim_while_processing)
    assert ingest.process_pending_events(db, "w") == 0
    stored = db.get(InboundEvent, "midflight-1")
    assert stored.processing_status == "processing"
    assert stored.lease_token == "new-owner-token"
    db.close(); engine.dispose()


def test_lease_reclaimed_during_failure_blocks_stale_retry(monkeypatch):
    """A stale handler failure must not release a lease owned by another worker."""
    import app.services.conversation_ingest as ingest
    from sqlalchemy import update
    engine, db = setup_db()
    event = InboundEvent(id="midflight-fail-1", workspace_id="w", connected_account_id="a",
        provider="telegram", provider_event_id="midflight-fail-event", payload={},
        processing_status="processing", lease_token="old-owner-token")
    db.add(event); db.commit()

    def reclaim_then_fail(session, _event):
        session.execute(update(InboundEvent).where(InboundEvent.id == "midflight-fail-1")
            .values(lease_token="new-owner-token"))
        session.commit()
        raise RuntimeError("stale worker failure")

    monkeypatch.setattr(ingest, "claim_pending_events",
        lambda *_args, **_kwargs: [("midflight-fail-1", "old-owner-token")])
    monkeypatch.setattr(ingest, "normalize_event", reclaim_then_fail)
    assert ingest.process_pending_events(db, "w") == 0
    stored = db.get(InboundEvent, "midflight-fail-1")
    assert stored.processing_status == "processing"
    assert stored.lease_token == "new-owner-token"
    assert stored.attempt_count == 0
    db.close(); engine.dispose()


def test_duplicate_provider_delivery_events_create_one_message():
    """Different webhook deliveries for one provider message must converge."""
    engine, db = setup_db()
    payload = {"update_id": 501, "message": {
        "message_id": 77, "date": 1760000000, "text": "Delivered once",
        "chat": {"id": 123, "type": "private"}, "from": {"id": 123},
    }}
    db.add_all([
        InboundEvent(id="duplicate-delivery-a", workspace_id="w", connected_account_id="a",
            provider="telegram", provider_event_id="update-a", payload=payload),
        InboundEvent(id="duplicate-delivery-b", workspace_id="w", connected_account_id="a",
            provider="telegram", provider_event_id="update-b", payload=payload),
    ])
    db.commit()

    assert process_pending_events(db, "w", limit=2) == 2
    messages = db.scalars(select(Message)).all()
    conversations = db.scalars(select(Conversation)).all()
    assert len(messages) == 1
    assert len(conversations) == 1
    assert messages[0].provider_message_id == "123:77"
    assert {row.processing_status for row in db.scalars(select(InboundEvent)).all()} == {"processed"}
    db.close(); engine.dispose()


def test_message_and_conversation_provider_identity_constraints_exist():
    """Database uniqueness is the final guard against concurrent duplicate inserts."""
    from sqlalchemy import inspect
    engine, db = setup_db()
    inspector = inspect(engine)
    conversation_constraints = {item["name"] for item in inspector.get_unique_constraints("conversations")}
    message_constraints = {item["name"] for item in inspector.get_unique_constraints("messages")}
    assert "uq_conversation_account_thread" in conversation_constraints
    assert "uq_message_account_provider_id" in message_constraints
    db.close(); engine.dispose()
