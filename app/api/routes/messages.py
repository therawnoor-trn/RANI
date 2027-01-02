"""Workspace-scoped unified search over normalized provider messages."""
from datetime import datetime
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import or_, select
from sqlalchemy.orm import Session

from app.core.security import require_api_key, require_actor_id
from app.core.workspaces import require_workspace_membership
from app.db.session import get_db
from app.models.connected_account import ConnectedAccount
from app.models.conversation import Conversation, Message

router = APIRouter(prefix="/v1/messages", tags=["messages"], dependencies=[Depends(require_api_key)])

SUPPORTED_PROVIDERS = {
    "gmail", "telegram", "whatsapp_business", "facebook_messenger", "instagram_messaging",
}


@router.get("/search")
def search_messages(
    workspace_id: str,
    q: str | None = Query(default=None, max_length=200),
    provider: str | None = Query(default=None),
    account_id: str | None = Query(default=None),
    direction: str | None = Query(default=None, pattern="^(inbound|outbound)$"),
    after: datetime | None = None,
    before: datetime | None = None,
    limit: int = Query(default=30, ge=1, le=100),
    offset: int = Query(default=0, ge=0, le=100000),
    x_actor_id: str = Depends(require_actor_id),
    db: Session = Depends(get_db),
):
    """Search indexed message history across connected providers in one workspace.

    Results are drawn from the normalized local message store; this endpoint
    never calls external providers and never crosses workspace boundaries.
    """
    require_workspace_membership(db, workspace_id, x_actor_id)
    if provider and provider not in SUPPORTED_PROVIDERS:
        raise HTTPException(status_code=422, detail="Unsupported message provider")
    if after and before and after > before:
        raise HTTPException(status_code=422, detail="'after' must not be later than 'before'")

    statement = (
        select(Message, Conversation, ConnectedAccount)
        .join(Conversation, Conversation.id == Message.conversation_id)
        .join(ConnectedAccount, ConnectedAccount.id == Message.connected_account_id)
        .where(
            Message.workspace_id == workspace_id,
            Conversation.workspace_id == workspace_id,
            ConnectedAccount.workspace_id == workspace_id,
        )
    )
    if provider:
        statement = statement.where(Message.provider == provider)
    if account_id:
        statement = statement.where(ConnectedAccount.id == account_id)
    if direction:
        statement = statement.where(Message.direction == direction)
    if after:
        statement = statement.where(Message.provider_timestamp >= after)
    if before:
        statement = statement.where(Message.provider_timestamp <= before)
    if q and q.strip():
        # Escape SQL LIKE metacharacters so the user's search is literal text.
        term = q.strip().replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_")
        pattern = f"%{term}%"
        statement = statement.where(or_(
            Message.body.ilike(pattern, escape="\\"),
            Message.sender_name.ilike(pattern, escape="\\"),
            Conversation.participant_name.ilike(pattern, escape="\\"),
            Conversation.provider_thread_id.ilike(pattern, escape="\\"),
        ))

    rows = db.execute(
        statement.order_by(Message.provider_timestamp.desc(), Message.id.desc())
        .limit(limit + 1).offset(offset)
    ).all()
    has_more = len(rows) > limit
    rows = rows[:limit]
    items = []
    for message, conversation, account in rows:
        items.append({
            "id": message.id,
            "provider_message_id": message.provider_message_id,
            "provider": message.provider,
            "account_id": account.id,
            "account_label": account.display_label,
            "conversation_id": conversation.id,
            "thread_id": conversation.provider_thread_id,
            "participant_id": conversation.participant_id,
            "participant_name": conversation.participant_name,
            "direction": message.direction,
            "sender_id": message.sender_id,
            "sender_name": message.sender_name,
            "body": message.body,
            "content_type": message.content_type,
            "timestamp": message.provider_timestamp,
        })
    return {
        "items": items,
        "limit": limit,
        "offset": offset,
        "has_more": has_more,
        "next_offset": offset + limit if has_more else None,
    }
