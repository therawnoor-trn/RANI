from app.domain.policies import ActionRisk, ApprovalDecision, evaluate_action

def test_reads_and_drafts_are_allowed():
    assert evaluate_action(ActionRisk.READ) == ApprovalDecision.ALLOW
    assert evaluate_action(ActionRisk.DRAFT) == ApprovalDecision.ALLOW

def test_send_requires_approval():
    assert evaluate_action(ActionRisk.SEND) == ApprovalDecision.REQUIRE_APPROVAL
    assert evaluate_action(ActionRisk.SEND, approved=True) == ApprovalDecision.ALLOW

def test_destructive_requires_approval():
    assert evaluate_action(ActionRisk.DESTRUCTIVE) == ApprovalDecision.REQUIRE_APPROVAL
