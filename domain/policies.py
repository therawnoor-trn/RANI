from enum import StrEnum

class ActionRisk(StrEnum):
    READ = "read"
    DRAFT = "draft"
    SEND = "send"
    DESTRUCTIVE = "destructive"

class ApprovalDecision(StrEnum):
    ALLOW = "allow"
    REQUIRE_APPROVAL = "require_approval"
    DENY = "deny"

def evaluate_action(risk: ActionRisk, *, approved: bool = False,
                    explicitly_allowed: bool = False) -> ApprovalDecision:
    """Fail closed: outbound/destructive actions need approval unless narrowly allowed."""
    if risk in (ActionRisk.READ, ActionRisk.DRAFT):
        return ApprovalDecision.ALLOW
    if approved or explicitly_allowed:
        return ApprovalDecision.ALLOW
    if risk in (ActionRisk.SEND, ActionRisk.DESTRUCTIVE):
        return ApprovalDecision.REQUIRE_APPROVAL
    return ApprovalDecision.DENY
