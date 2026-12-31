import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine, select
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from cryptography.fernet import Fernet
from app.db.base import Base
from app.models.identity import User, Workspace, WorkspaceMember
from app.models.personal_agent import PersonalAgentProfile
from app.api.routes.personal_agent import _authorized_workspace, ProfileInput, create_profile, list_profiles, update_profile, delete_profile
from app.core.config import settings

@pytest.fixture()
def db(monkeypatch):
    engine=create_engine("sqlite://", connect_args={"check_same_thread":False}, poolclass=StaticPool)
    Base.metadata.create_all(engine); session=sessionmaker(bind=engine)()
    session.add_all([User(id="u1",email="u1@example.com"),User(id="u2",email="u2@example.com"),
        Workspace(id="personal",name="Personal",kind="personal",plan_code="personal_plus",subscription_status="active"),
        Workspace(id="free",name="Free",kind="personal",plan_code="free",subscription_status="inactive"),
        Workspace(id="business",name="Business",kind="business",plan_code="personal_plus",subscription_status="active")])
    session.flush(); session.add(WorkspaceMember(id="m1",workspace_id="personal",user_id="u1",role="owner")); session.commit()
    monkeypatch.setattr(settings,"credential_encryption_key",Fernet.generate_key().decode())
    yield session; session.close(); engine.dispose()

def test_paid_personal_workspace_required(db):
    with pytest.raises(HTTPException) as free: _authorized_workspace(db,"free","u1")
    assert free.value.status_code == 404 # not member of this workspace
    with pytest.raises(HTTPException) as business: _authorized_workspace(db,"business","u1")
    assert business.value.status_code == 404
    db.add(WorkspaceMember(id="m2",workspace_id="free",user_id="u1",role="owner")); db.commit()
    with pytest.raises(HTTPException) as denied: _authorized_workspace(db,"free","u1")
    assert denied.value.status_code == 402

def test_profile_encrypted_and_owner_scoped(db):
    payload=ProfileInput(relationship="Friend",context="We met at university",boundaries="Never promise money",reply_style="Warm and friendly")
    created=create_profile("personal",payload,"u1",db)
    row=db.get(PersonalAgentProfile,created["id"])
    assert "We met at university" not in row.context_ciphertext
    assert "Never promise money" not in row.boundaries_ciphertext
    assert created["context"] == "We met at university"
    assert len(list_profiles("personal","u1",db)) == 1
    with pytest.raises(HTTPException) as other_user: list_profiles("personal","u2",db)
    assert other_user.value.status_code == 404

def test_autonomous_modes_rejected(db):
    with pytest.raises(HTTPException) as exc:
        create_profile("personal",ProfileInput(relationship="Friend",autonomy_mode="autonomous"),"u1",db)
    assert exc.value.status_code == 422

def test_delete_profile_removes_record(db):
    created=create_profile("personal",ProfileInput(relationship="Partner",context="private"),"u1",db)
    delete_profile("personal",created["id"],"u1",db)
    assert db.scalar(select(PersonalAgentProfile).where(PersonalAgentProfile.id==created["id"])) is None


def test_update_reencrypts_context_and_keeps_draft_only(db):
    created=create_profile("personal",ProfileInput(relationship="Friend",context="old"),"u1",db)
    updated=update_profile("personal",created["id"],ProfileInput(relationship="Close friend",context="new",boundaries="No sensitive advice",reply_style="Short and direct"),"u1",db)
    assert updated["relationship"] == "Close friend"
    assert updated["context"] == "new"
    assert updated["autonomy_mode"] == "draft_only"

def test_non_owner_cannot_delete_another_profile(db):
    created=create_profile("personal",ProfileInput(relationship="Friend"),"u1",db)
    with pytest.raises(HTTPException) as exc:
        delete_profile("personal",created["id"],"u2",db)
    assert exc.value.status_code == 404
