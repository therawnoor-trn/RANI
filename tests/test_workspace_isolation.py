import pytest
from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool
from app.db.base import Base
from app.models.identity import User, Workspace, WorkspaceMember
from app.models.connected_account import ConnectedAccount
from app.core.workspaces import require_workspace_membership

@pytest.fixture()
def db():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False},
                           poolclass=StaticPool)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine)
    session = Session()
    session.add_all([
        User(id="u1", email="one@example.com"),
        User(id="u2", email="two@example.com"),
        Workspace(id="w1", name="Personal", kind="personal"),
        Workspace(id="w2", name="Client", kind="business"),
    ])
    session.flush()
    session.add_all([
        WorkspaceMember(id="m1", workspace_id="w1", user_id="u1", role="owner"),
        WorkspaceMember(id="m2", workspace_id="w2", user_id="u2", role="owner"),
        ConnectedAccount(id="a1", workspace_id="w1", provider="telegram",
                         provider_account_id="bot-1", status="connected",
                         credentials_ref="vault://secret/one"),
        ConnectedAccount(id="a2", workspace_id="w2", provider="gmail",
                         provider_account_id="acct-2", status="connected",
                         credentials_ref="vault://secret/two"),
    ])
    session.commit()
    yield session
    session.close()
    engine.dispose()

def test_member_can_access_own_workspace(db):
    assert require_workspace_membership(db, "w1", "u1").role == "owner"

def test_non_member_cannot_access_workspace(db):
    with pytest.raises(HTTPException) as exc:
        require_workspace_membership(db, "w2", "u1")
    assert exc.value.status_code == 404

def test_unknown_actor_is_rejected(db):
    with pytest.raises(HTTPException) as exc:
        require_workspace_membership(db, "w1", None)
    assert exc.value.status_code == 401
