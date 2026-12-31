from pydantic import BaseModel, Field
from app.domain.policies import ActionRisk

class ActionCheckRequest(BaseModel):
    workspace_id: str = Field(min_length=1, max_length=128)
    connector: str
    capability: str
    risk: ActionRisk
    payload: dict
    approved: bool = False

class ActionCheckResponse(BaseModel):
    decision: str
    requires_approval: bool
    reason: str
