from uuid import uuid4
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.orm import Session
from app.core.security import require_api_key, require_actor_id
from app.core.workspaces import require_workspace_membership
from app.db.session import get_db
from app.models.identity import Workspace
from app.models.personal_agent import PersonalAgentProfile
from app.services.secret_store import encrypt_secret, decrypt_secret

router = APIRouter(prefix="/v1/workspaces/{workspace_id}/personal-agent", tags=["personal-agent"], dependencies=[Depends(require_api_key)])
ALLOWED_RELATIONSHIPS = {"Friend", "Close friend", "Family member", "Partner", "Colleague", "Client", "Someone I'm getting to know", "Other"}
ALLOWED_STYLES = {"My natural style", "Warm and friendly", "Short and direct", "Playful and casual", "Thoughtful and composed", "Professional"}

class ProfileInput(BaseModel):
    relationship: str = Field(min_length=1, max_length=64)
    context: str = Field(default="", max_length=12000)
    boundaries: str = Field(default="", max_length=8000)
    reply_style: str = Field(default="My natural style", max_length=64)
    autonomy_mode: str = "draft_only"

def _authorized_workspace(db: Session, workspace_id: str, actor_id: str) -> Workspace:
    require_workspace_membership(db, workspace_id, actor_id)
    workspace = db.get(Workspace, workspace_id)
    if workspace is None or workspace.kind != "personal":
        raise HTTPException(status_code=404, detail="Workspace not found")
    if workspace.plan_code != "personal_plus" or workspace.subscription_status != "active":
        raise HTTPException(status_code=402, detail="Personal Agent requires an active Personal paid plan")
    return workspace

def _view(row: PersonalAgentProfile) -> dict:
    return {"id": row.id, "relationship": row.relationship_label,
            "context": decrypt_secret(row.context_ciphertext),
            "boundaries": decrypt_secret(row.boundaries_ciphertext),
            "reply_style": row.reply_style, "autonomy_mode": row.autonomy_mode,
            "created_at": row.created_at, "updated_at": row.updated_at}

@router.get("/profiles")
def list_profiles(workspace_id: str, actor_id: str = Depends(require_actor_id), db: Session = Depends(get_db)):
    _authorized_workspace(db, workspace_id, actor_id)
    rows = db.scalars(select(PersonalAgentProfile).where(
        PersonalAgentProfile.workspace_id == workspace_id, PersonalAgentProfile.owner_id == actor_id
    ).order_by(PersonalAgentProfile.updated_at.desc())).all()
    return [_view(row) for row in rows]

@router.post("/profiles", status_code=201)
def create_profile(workspace_id: str, payload: ProfileInput, actor_id: str = Depends(require_actor_id), db: Session = Depends(get_db)):
    _authorized_workspace(db, workspace_id, actor_id)
    if payload.relationship not in ALLOWED_RELATIONSHIPS or payload.reply_style not in ALLOWED_STYLES:
        raise HTTPException(status_code=422, detail="Unsupported relationship or reply style")
    if payload.autonomy_mode != "draft_only":
        raise HTTPException(status_code=422, detail="Only draft-only profiles are currently supported")
    row = PersonalAgentProfile(id=str(uuid4()), workspace_id=workspace_id, owner_id=actor_id,
        relationship_label=payload.relationship, context_ciphertext=encrypt_secret(payload.context),
        boundaries_ciphertext=encrypt_secret(payload.boundaries), reply_style=payload.reply_style, autonomy_mode="draft_only")
    db.add(row); db.commit(); db.refresh(row)
    return _view(row)

@router.put("/profiles/{profile_id}")
def update_profile(workspace_id: str, profile_id: str, payload: ProfileInput, actor_id: str = Depends(require_actor_id), db: Session = Depends(get_db)):
    _authorized_workspace(db, workspace_id, actor_id)
    if payload.relationship not in ALLOWED_RELATIONSHIPS or payload.reply_style not in ALLOWED_STYLES:
        raise HTTPException(status_code=422, detail="Unsupported relationship or reply style")
    if payload.autonomy_mode != "draft_only":
        raise HTTPException(status_code=422, detail="Only draft-only profiles are currently supported")
    row = db.scalar(select(PersonalAgentProfile).where(PersonalAgentProfile.id == profile_id, PersonalAgentProfile.workspace_id == workspace_id, PersonalAgentProfile.owner_id == actor_id))
    if row is None: raise HTTPException(status_code=404, detail="Profile not found")
    row.relationship_label = payload.relationship
    row.context_ciphertext = encrypt_secret(payload.context)
    row.boundaries_ciphertext = encrypt_secret(payload.boundaries)
    row.reply_style = payload.reply_style; row.autonomy_mode = "draft_only"
    db.commit(); db.refresh(row)
    return _view(row)

@router.delete("/profiles/{profile_id}", status_code=204)
def delete_profile(workspace_id: str, profile_id: str, actor_id: str = Depends(require_actor_id), db: Session = Depends(get_db)):
    _authorized_workspace(db, workspace_id, actor_id)
    row = db.scalar(select(PersonalAgentProfile).where(PersonalAgentProfile.id == profile_id, PersonalAgentProfile.workspace_id == workspace_id, PersonalAgentProfile.owner_id == actor_id))
    if row is None: raise HTTPException(status_code=404, detail="Profile not found")
    db.delete(row); db.commit()
