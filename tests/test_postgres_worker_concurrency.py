"""Opt-in PostgreSQL concurrency test.

Set RANI_TEST_POSTGRES_URL to a dedicated, migrated test database. The test
creates and removes only its own workspace/account/events; it never drops
schema objects or touches application records.
"""
import os
from concurrent.futures import ThreadPoolExecutor
from uuid import uuid4

import pytest
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker

from app.models.identity import User, Workspace
from app.models.connected_account import ConnectedAccount
from app.models.audit import InboundEvent
from app.services.conversation_ingest import claim_pending_events


URL = os.getenv("RANI_TEST_POSTGRES_URL")
pytestmark = pytest.mark.skipif(not URL, reason="RANI_TEST_POSTGRES_URL is not configured")


def test_two_postgres_workers_claim_disjoint_batches():
    engine = create_engine(URL, pool_pre_ping=True)
    Session = sessionmaker(bind=engine, expire_on_commit=False)
    suffix = uuid4().hex
    user_id, workspace_id, account_id = f"u-{suffix}", f"w-{suffix}", f"a-{suffix}"
    event_ids = [f"e-{suffix}-{i}" for i in range(12)]
    try:
        with Session.begin() as db:
            db.add(User(id=user_id, email=f"{suffix}@rani-test.invalid"))
            db.add(Workspace(id=workspace_id, name=f"Concurrency {suffix}", kind="business"))
            db.flush()
            # Workspace ownership is not needed for the event foreign keys.
            db.add(ConnectedAccount(
                id=account_id, workspace_id=workspace_id, provider="telegram",
                provider_account_id=suffix, status="connected", provider_metadata={},
            ))
            db.flush()
            for event_id in event_ids:
                db.add(InboundEvent(
                    id=event_id, workspace_id=workspace_id, connected_account_id=account_id,
                    provider="telegram", provider_event_id=event_id, payload={},
                ))

        def claim():
            with Session() as db:
                return claim_pending_events(db, workspace_id, limit=6)

        with ThreadPoolExecutor(max_workers=2) as pool:
            first, second = list(pool.map(lambda _: claim(), range(2)))

        assert len(first) == 6
        assert len(second) == 6
        first_ids = {event_id for event_id, _ in first}
        second_ids = {event_id for event_id, _ in second}
        assert first_ids.isdisjoint(second_ids)
        assert first_ids | second_ids == set(event_ids)
        assert all(token for _, token in first + second)
    finally:
        with Session.begin() as db:
            db.execute(InboundEvent.__table__.delete().where(InboundEvent.workspace_id == workspace_id))
            db.execute(ConnectedAccount.__table__.delete().where(ConnectedAccount.id == account_id))
            db.execute(Workspace.__table__.delete().where(Workspace.id == workspace_id))
            db.execute(User.__table__.delete().where(User.id == user_id))
        engine.dispose()
