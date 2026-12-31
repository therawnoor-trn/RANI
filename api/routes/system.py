from fastapi import APIRouter, Depends
from app.core.security import require_api_key
from app.connectors.registry import registry
from app.schemas.actions import ActionCheckRequest, ActionCheckResponse
from app.domain.policies import evaluate_action, ApprovalDecision

router = APIRouter(prefix="/v1", dependencies=[Depends(require_api_key)])

@router.get("/connectors")
def list_connectors():
    return [
        {"key": c.key, "name": c.display_name,
         "capabilities": [
             {"name": cap.name, "description": cap.description,
              "risk": cap.risk, "input_schema": cap.input_schema}
             for cap in c.capabilities
         ]}
        for c in registry.list_connectors()
    ]

@router.post("/actions/check", response_model=ActionCheckResponse)
def check_action(request: ActionCheckRequest):
    connector = registry.get(request.connector)
    capability = next((c for c in connector.capabilities if c.name == request.capability), None)
    if capability is None:
        return ActionCheckResponse(
            decision="deny", requires_approval=False,
            reason="Capability is not registered for this connector",
        )
    if capability.risk != request.risk.value:
        return ActionCheckResponse(
            decision="deny", requires_approval=False,
            reason="Requested risk does not match the registered capability",
        )
    decision = evaluate_action(request.risk, approved=request.approved)
    return ActionCheckResponse(
        decision=decision.value,
        requires_approval=decision == ApprovalDecision.REQUIRE_APPROVAL,
        reason=("Approval required before execution" if decision == ApprovalDecision.REQUIRE_APPROVAL
                else "Action passed the policy check"),
    )
