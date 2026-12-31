from fastapi import Header, HTTPException
from sqlalchemy.orm import Session
from sqlalchemy import select
from app.models.identity import WorkspaceMember

def require_workspace_membership(
    db: Session,
    workspace_id: str,
    actor_id: str | None,
) -> WorkspaceMember:
    # X-Actor-ID is a development identity shim, not production authentication.
    if not actor_id:
        raise HTTPException(status_code=401, detail="Missing actor identity")
    membership = db.scalar(select(WorkspaceMember).where(
        WorkspaceMember.workspace_id == workspace_id,
        WorkspaceMember.user_id == actor_id,
    ))
    if membership is None:
        # Deliberately return the same response for unknown workspace and non-member.
        raise HTTPException(status_code=404, detail="Workspace not found")
    return membership
