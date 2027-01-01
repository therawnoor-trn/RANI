from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_same_origin_guard_requires_exact_origin_and_rejects_missing_origin():
    source = (ROOT / "lib/request-security.ts").read_text()
    assert 'request.headers.get("origin")' in source
    assert 'request.headers.get("x-forwarded-host")' in source
    assert 'request.headers.get("x-forwarded-proto")' in source
    assert 'new URL(origin).origin === expectedOrigin' in source
    assert 'if (!origin || origin === "null") return false;' in source


def test_all_cookie_authenticated_mutations_have_origin_guard():
    routes = [
        "app/api/rani/auth/session/route.ts",
        "app/api/rani/auth/session/cookie/route.ts",
        "app/api/rani/workspaces/route.ts",
        "app/api/rani/personal-agent/profiles/route.ts",
        "app/api/rani/personal-agent/profiles/[profileId]/route.ts",
    ]
    for relative in routes:
        source = (ROOT / relative).read_text()
        assert "hasSameOrigin(request)" in source, relative


def test_personal_agent_create_update_delete_are_guarded_before_mutation():
    route = (ROOT / "app/api/rani/personal-agent/profiles/route.ts").read_text()
    item_route = (ROOT / "app/api/rani/personal-agent/profiles/[profileId]/route.ts").read_text()
    assert route.index("hasSameOrigin(request)") < route.index("export async function POST") + 200
    assert item_route.count("hasSameOrigin(request)") == 2


def test_workspace_selection_has_no_fixed_workspace_environment_fallback():
    source = (ROOT / "lib/rani-api.ts").read_text()
    env = (ROOT / ".env.example").read_text()
    assert 'jar.get("rani_workspace")?.value || ""' in source
    assert "RANI_WORKSPACE_ID" not in source
    assert "RANI_WORKSPACE_ID" not in env


def test_activity_proxy_uses_server_side_workspace_credentials_and_live_api():
    route = (ROOT / "app/api/rani/activity/route.ts").read_text()
    assert 'raniApiConfig()' in route
    assert '/v1/connections/activity?workspace_id=' in route
    assert 'cache: "no-store"' in route
    assert 'cfg.headers' in route
    assert 'process.env' not in route


def test_approval_mutation_proxies_require_same_origin_and_server_side_credentials():
    decision = (ROOT / "app/api/rani/approvals/[approvalId]/decision/route.ts").read_text()
    execute = (ROOT / "app/api/rani/approvals/[approvalId]/execute/route.ts").read_text()
    for source in (decision, execute):
        assert "hasSameOrigin(request)" in source
        assert "raniApiConfig()" in source
        assert "cfg.headers" in source
        assert "cfg.workspaceId" in source
        assert 'method: "POST"' in source
        assert "cache: \"no-store\"" in source
    assert 'body.decision !== "approve" && body.decision !== "reject"' in decision


def test_approval_creation_proxy_is_same_origin_and_workspace_bound():
    route = (ROOT / "app/api/rani/approvals/route.ts").read_text()
    assert "hasSameOrigin(request)" in route
    assert 'body.workspace_id !== cfg.workspaceId' in route
    assert 'method: "POST"' in route
    assert 'raniApiConfig()' in route
    assert 'cfg.headers' in route


def test_live_inbox_supports_gmail_reply_approval_with_explicit_subject():
    source = (ROOT / "app/page.tsx").read_text()
    assert 'provider === "gmail" ? "gmail_send"' in source
    assert 'provider === "gmail" ? { to: participantId, subject: replySubject.trim(), body: draft.trim(), conversation_id: active.id }' in source
    assert 'placeholder="Original email subject required"' in source
    assert 'The original email subject is unavailable. Sync this conversation before replying.' in source


def test_search_proxy_uses_authenticated_workspace_and_bounded_query():
    route = (ROOT / "app/api/rani/search/route.ts").read_text()
    assert "raniApiConfig()" in route
    assert "cfg.workspaceId" in route
    assert 'incoming.get("q")' in route
    assert "q.length < 2 || q.length > 200" in route
    assert '"provider", "account_id"' in route
    assert 'cache: "no-store"' in route
    assert "process.env" not in route


def test_provider_health_check_proxy_is_same_origin_workspace_bound_and_server_authenticated():
    route = (ROOT / "app/api/rani/connections/[accountId]/check/route.ts").read_text()
    assert "hasSameOrigin(request)" in route
    assert "raniApiConfig()" in route
    assert "cfg.unauthenticated" in route
    assert "cfg.workspaceId" in route
    assert 'method: "POST"' in route
    assert 'cache: "no-store"' in route
    assert "cfg.headers" in route
    assert "process.env" not in route


def test_connection_health_ui_only_exposes_live_check_to_workspace_admins():
    source = (ROOT / "app/page.tsx").read_text()
    assert "checkProviderConnection" in source
    assert '"Check connection"' in source
    assert 'role === "owner"' in source and 'role === "admin"' in source
    assert 'method: "POST"' in source


def test_integration_health_exposes_reconnect_paths_for_action_required_accounts():
    source = (ROOT / "app/page.tsx").read_text()
    assert "function startReconnect(provider: string)" in source
    assert "void connectGmail()" in source
    assert 'void connectMeta(provider)' in source
    assert '>Reconnect<' in source
    assert 'item.status === "action_required"' in source


def test_public_auth_proxies_forward_only_railway_edge_client_ip():
    helper = (ROOT / "lib/request-security.ts").read_text()
    assert 'request.headers.get("x-real-ip")' in helper
    assert '"X-RANI-Client-IP": ip' in helper
    routes = [
        "app/api/rani/auth/login/route.ts",
        "app/api/rani/auth/register/route.ts",
        "app/api/rani/auth/password-reset/request/route.ts",
    ]
    for relative in routes:
        source = (ROOT / relative).read_text()
        assert "trustedClientIpHeader(request)" in source, relative
