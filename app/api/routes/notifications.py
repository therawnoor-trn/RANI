from datetime import datetime, timezone
from uuid import uuid4
from fastapi import APIRouter, Depends, HTTPException, Query
from pydantic import BaseModel, Field
from sqlalchemy import select, update
from sqlalchemy.orm import Session
from app.core.security import require_api_key, require_actor_id
from app.core.workspaces import require_workspace_membership
from app.db.session import get_db
from app.models.notification import Notification, NotificationPreference

router = APIRouter(prefix="/v1/notifications", dependencies=[Depends(require_api_key)])

class PreferenceUpdate(BaseModel):
    enabled: bool = True
    categories: dict[str, bool] = Field(default_factory=dict)

@router.get("")
def list_notifications(workspace_id: str, unread_only: bool = False,
                       limit: int = Query(50, ge=1, le=100), x_actor_id: str = Depends(require_actor_id),
                       db: Session = Depends(get_db)):
    require_workspace_membership(db, workspace_id, x_actor_id)
    q = select(Notification).where(Notification.workspace_id == workspace_id, Notification.recipient_user_id == x_actor_id)
    if unread_only: q = q.where(Notification.read_at.is_(None))
    rows = db.scalars(q.order_by(Notification.created_at.desc()).limit(limit)).all()
    unread = db.scalar(select(__import__('sqlalchemy').func.count()).select_from(Notification).where(
        Notification.workspace_id == workspace_id, Notification.recipient_user_id == x_actor_id,
        Notification.read_at.is_(None))) or 0
    return {"items": [{"id": n.id, "category": n.category, "title": n.title, "body": n.body,
        "target_type": n.target_type, "target_id": n.target_id, "metadata": n.metadata_json,
        "read_at": n.read_at, "created_at": n.created_at} for n in rows], "unread_count": unread}

@router.post("/{notification_id}/read")
def mark_read(notification_id: str, workspace_id: str, x_actor_id: str = Depends(require_actor_id), db: Session = Depends(get_db)):
    require_workspace_membership(db, workspace_id, x_actor_id)
    item = db.scalar(select(Notification).where(Notification.id == notification_id,
        Notification.workspace_id == workspace_id, Notification.recipient_user_id == x_actor_id))
    if not item: raise HTTPException(404, "Notification not found")
    if item.read_at is None: item.read_at = datetime.now(timezone.utc); db.commit()
    return {"id": item.id, "read": True, "read_at": item.read_at}

@router.post("/read-all")
def mark_all_read(workspace_id: str, x_actor_id: str = Depends(require_actor_id), db: Session = Depends(get_db)):
    require_workspace_membership(db, workspace_id, x_actor_id)
    now = datetime.now(timezone.utc)
    result = db.execute(update(Notification).where(Notification.workspace_id == workspace_id,
        Notification.recipient_user_id == x_actor_id, Notification.read_at.is_(None)).values(read_at=now))
    db.commit()
    return {"marked_read": result.rowcount or 0}

@router.get("/preferences")
def get_preferences(workspace_id: str, x_actor_id: str = Depends(require_actor_id), db: Session = Depends(get_db)):
    require_workspace_membership(db, workspace_id, x_actor_id)
    pref = db.scalar(select(NotificationPreference).where(NotificationPreference.workspace_id == workspace_id,
        NotificationPreference.user_id == x_actor_id))
    return {"enabled": pref.enabled if pref else True, "categories": pref.categories if pref else
        {"approvals": True, "delivery": True, "webhooks": True, "connections": True}}

@router.put("/preferences")
def update_preferences(body: PreferenceUpdate, workspace_id: str, x_actor_id: str = Depends(require_actor_id), db: Session = Depends(get_db)):
    require_workspace_membership(db, workspace_id, x_actor_id)
    allowed = {"approvals", "delivery", "webhooks", "connections"}
    if set(body.categories) - allowed: raise HTTPException(422, "Unknown notification category")
    pref = db.scalar(select(NotificationPreference).where(NotificationPreference.workspace_id == workspace_id,
        NotificationPreference.user_id == x_actor_id))
    if pref is None:
        pref = NotificationPreference(id=str(uuid4()), workspace_id=workspace_id, user_id=x_actor_id,
            enabled=body.enabled, categories=body.categories)
        db.add(pref)
    else:
        pref.enabled = body.enabled; pref.categories = body.categories
    db.commit()
    return {"enabled": pref.enabled, "categories": pref.categories}
