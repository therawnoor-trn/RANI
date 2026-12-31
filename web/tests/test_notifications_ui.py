from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

def test_notification_centre_is_present_and_uses_live_api():
    page = (ROOT / "app/page.tsx").read_text()
    assert '"Notifications"' in page
    assert 'fetch("/api/rani/notifications"' in page
    assert 'markAllNotificationsRead' in page
    assert 'markNotificationRead' in page

def test_notification_proxy_is_server_side_and_workspace_scoped():
    route = (ROOT / "app/api/rani/notifications/route.ts").read_text()
    assert "raniApiConfig" in route
    assert "cfg.workspaceId" in route
    assert "/v1/notifications?workspace_id=" in route
    assert 'cache: "no-store"' in route
