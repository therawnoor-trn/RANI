from uuid import uuid4
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.models.identity import WorkspaceMember
from app.models.notification import Notification, NotificationPreference

DEFAULT_CATEGORIES = {"approvals": True, "delivery": True, "webhooks": True, "connections": True}

def notify_workspace(db: Session, workspace_id: str, category: str, title: str, body: str,
                     dedupe_key: str, target_type: str | None = None, target_id: str | None = None,
                     metadata: dict | None = None) -> int:
    members = db.scalars(select(WorkspaceMember).where(WorkspaceMember.workspace_id == workspace_id)).all()
    created = 0
    for member in members:
        pref = db.scalar(select(NotificationPreference).where(
            NotificationPreference.workspace_id == workspace_id, NotificationPreference.user_id == member.user_id))
        if pref and (not pref.enabled or pref.categories.get(category, True) is False):
            continue
        exists = db.scalar(select(Notification.id).where(Notification.recipient_user_id == member.user_id,
            Notification.dedupe_key == dedupe_key))
        if exists:
            continue
        db.add(Notification(id=str(uuid4()), workspace_id=workspace_id, recipient_user_id=member.user_id,
            category=category, title=title[:160], body=body[:500], target_type=target_type,
            target_id=target_id, dedupe_key=dedupe_key[:255], metadata_json=metadata or {}))
        created += 1
    return created
