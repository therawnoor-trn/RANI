from uuid import uuid4

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.identity import User, Workspace, WorkspaceMember


def ensure_personal_workspace(db: Session, user: User) -> Workspace:
    """Give every authenticated account a private default workspace."""
    membership = db.scalar(
        select(WorkspaceMember).where(WorkspaceMember.user_id == user.id).limit(1)
    )
    if membership is not None:
        workspace = db.get(Workspace, membership.workspace_id)
        if workspace is not None:
            return workspace

    display = (user.display_name or user.email.partition("@")[0] or "RANI").strip()
    workspace = Workspace(
        id=str(uuid4()),
        name=f"{display}'s workspace"[:160],
        kind="personal",
    )
    db.add(workspace)
    db.flush()
    db.add(WorkspaceMember(
        id=str(uuid4()),
        workspace_id=workspace.id,
        user_id=user.id,
        role="owner",
    ))
    db.flush()
    return workspace
