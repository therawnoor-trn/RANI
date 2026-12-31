import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.db.base import Base
from app.models.identity import User, Workspace, WorkspaceMember
from app.models.notification import Notification, NotificationPreference
from app.services.notifications import notify_workspace
from app.api.routes.notifications import list_notifications, mark_read, mark_all_read, update_preferences, PreferenceUpdate

@pytest.fixture()
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    Base.metadata.create_all(engine)
    session = sessionmaker(bind=engine)()
    session.add_all([User(id="u1", email="one@example.com"), User(id="u2", email="two@example.com"),
        User(id="outsider", email="out@example.com"), Workspace(id="w1", name="Workspace", kind="business"),
        Workspace(id="w2", name="Other", kind="business")])
    session.flush()
    session.add_all([WorkspaceMember(id="m1", workspace_id="w1", user_id="u1", role="owner"),
        WorkspaceMember(id="m2", workspace_id="w1", user_id="u2", role="member"),
        WorkspaceMember(id="m3", workspace_id="w2", user_id="outsider", role="owner")])
    session.commit()
    yield session
    session.close(); engine.dispose()

def test_notification_fans_out_to_workspace_members_and_deduplicates(db):
    assert notify_workspace(db, "w1", "approvals", "Approval", "Needs review", "approval:1") == 2
    db.commit()
    assert notify_workspace(db, "w1", "approvals", "Approval", "Needs review", "approval:1") == 0
    db.commit()
    rows = db.scalars(select(Notification).where(Notification.workspace_id == "w1")).all()
    assert len(rows) == 2
    assert {row.recipient_user_id for row in rows} == {"u1", "u2"}

def test_notifications_are_workspace_and_recipient_scoped(db):
    notify_workspace(db, "w1", "delivery", "Sent", "A message was sent", "send:1"); db.commit()
    result = list_notifications("w1", False, 50, "u1", db)
    assert result["unread_count"] == 1 and len(result["items"]) == 1
    with pytest.raises(HTTPException) as exc:
        list_notifications("w1", False, 50, "outsider", db)
    assert exc.value.status_code == 404

def test_read_state_is_per_user_and_read_all_is_scoped(db):
    notify_workspace(db, "w1", "delivery", "Sent", "A message was sent", "send:2"); db.commit()
    item = db.scalar(select(Notification).where(Notification.recipient_user_id == "u1"))
    assert mark_read(item.id, "w1", "u1", db)["read"] is True
    assert list_notifications("w1", False, 50, "u1", db)["unread_count"] == 0
    assert list_notifications("w1", False, 50, "u2", db)["unread_count"] == 1
    assert mark_all_read("w1", "u2", db)["marked_read"] == 1

def test_preferences_can_disable_categories_and_unknown_categories_rejected(db):
    saved = update_preferences(PreferenceUpdate(enabled=True, categories={"delivery": False}), "w1", "u1", db)
    assert saved["categories"]["delivery"] is False
    assert notify_workspace(db, "w1", "delivery", "Sent", "A message was sent", "send:3") == 1
    db.commit()
    assert db.scalar(select(Notification).where(Notification.recipient_user_id == "u1", Notification.dedupe_key == "send:3")) is None
    with pytest.raises(HTTPException) as exc:
        update_preferences(PreferenceUpdate(categories={"unknown": False}), "w1", "u1", db)
    assert exc.value.status_code == 422
