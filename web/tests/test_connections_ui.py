from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_connection_routes_are_server_side_and_origin_guarded():
    routes = [
        ROOT / "app/api/rani/connections/gmail/start/route.ts",
        ROOT / "app/api/rani/connections/telegram/route.ts",
        ROOT / "app/api/rani/connections/whatsapp/route.ts",
        ROOT / "app/api/rani/connections/[accountId]/route.ts",
        ROOT / "app/api/rani/connections/[accountId]/sync/route.ts",
    ]
    for route in routes:
        source = route.read_text()
        assert "raniApiConfig" in source
        assert "hasSameOrigin(request)" in source
        assert "headers" in source and ".headers" in source


def test_connection_ui_has_real_provider_actions_and_no_fake_enabled_meta_buttons():
    source = (ROOT / "app/page.tsx").read_text()
    assert '"/api/rani/connections/gmail/start"' in source
    assert '"telegram"' in source and '"whatsapp"' in source
    assert "Disconnect" in source and "Sync now" in source
    assert "Not implemented yet" not in source
    assert "Connection setup unavailable in preview" not in source


def test_connection_api_never_renders_stored_credentials():
    source = (ROOT / "app/api/rani/connections/route.ts").read_text()
    assert "credentials_ciphertext" not in source
    assert "no-store" in source


def test_gmail_oauth_callback_returns_to_workspace_after_success():
    api_source = (ROOT.parent / "api/app/api/routes/connections.py").read_text()
    assert "RedirectResponse" in api_source
    assert "connected=gmail" in api_source


def test_meta_graph_version_is_configurable_and_current_default_is_pinned():
    config = (ROOT.parent / "api/app/core/config.py").read_text()
    providers = (ROOT.parent / "api/app/connectors/providers.py").read_text()
    assert 'meta_graph_version: str = "v27.0"' in config
    assert 'GRAPH_API = f"https://graph.facebook.com/{settings.meta_graph_version}"' in providers


def test_integration_health_proxy_uses_server_workspace_credentials():
    route = (ROOT / "app/api/rani/connections/health/route.ts").read_text()
    assert "raniApiConfig()" in route
    assert "/v1/connections/health?workspace_id=" in route
    assert "cfg.headers" in route and 'cache: "no-store"' in route
    assert "process.env" not in route


def test_dead_letter_requeue_proxy_is_workspace_bound_and_uses_post():
    route = (ROOT / "app/api/rani/connections/health/[eventId]/requeue/route.ts").read_text()
    assert "raniApiConfig()" in route
    assert "/v1/connections/webhook-queue/" in route
    assert 'method: "POST"' in route
    assert "cfg.workspaceId" in route and "cfg.headers" in route
    assert "hasSameOrigin(request)" in route
    assert "encodeURIComponent(eventId)" in route


def test_connections_screen_surfaces_health_and_admin_gated_requeue_api():
    source = (ROOT / "app/page.tsx").read_text()
    assert 'Integration health' in source
    assert 'Dead-letter events' in source
    assert 'requeueWebhookEvent(event.id)' in source
    assert 'role === "owner"' in source and 'role === "admin"' in source
    assert 'worker.age_seconds' in source
