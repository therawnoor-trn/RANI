from fastapi import APIRouter, Depends, Header
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.security import require_api_key, require_actor_id
from app.core.workspaces import require_workspace_membership
from app.db.session import get_db
from app.models.identity import WorkspaceMember, Workspace
from app.models.connected_account import ConnectedAccount

router = APIRouter(prefix="/v1", dependencies=[Depends(require_api_key)])

@router.get("/workspaces")
def list_my_workspaces(
    x_actor_id: str = Depends(require_actor_id),
    db: Session = Depends(get_db),
):
    if not x_actor_id:
        from fastapi import HTTPException
        raise HTTPException(status_code=401, detail="Missing actor identity")
    rows = db.execute(
        select(Workspace, WorkspaceMember.role)
        .join(WorkspaceMember, WorkspaceMember.workspace_id == Workspace.id)
        .where(WorkspaceMember.user_id == x_actor_id)
    ).all()
    return [{"id": w.id, "name": w.name, "kind": w.kind, "role": role} for w, role in rows]

@router.get("/workspaces/{workspace_id}/connected-accounts")
def list_connected_accounts(
    workspace_id: str,
    x_actor_id: str = Depends(require_actor_id),
    db: Session = Depends(get_db),
):
    require_workspace_membership(db, workspace_id, x_actor_id)
    rows = db.scalars(select(ConnectedAccount).where(
        ConnectedAccount.workspace_id == workspace_id
    )).all()
    # Never return credential material or credential references to clients.
    return [{
        "id": a.id, "provider": a.provider, "provider_account_id": a.provider_account_id,
        "display_label": a.display_label, "status": a.status, "created_at": a.created_at,
    } for a in rows]
