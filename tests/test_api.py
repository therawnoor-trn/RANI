from fastapi.testclient import TestClient
from app.main import app

client = TestClient(app)
HEADERS = {"X-API-Key": "dev-only-change-me"}

def test_health_is_public():
    assert client.get("/health").json()["status"] == "ok"

def test_connector_registry_requires_auth():
    assert client.get("/v1/connectors").status_code == 401
    response = client.get("/v1/connectors", headers=HEADERS)
    assert response.status_code == 200
    assert {item["key"] for item in response.json()} == {"gmail", "telegram", "whatsapp_business"}

def test_send_action_requires_approval():
    response = client.post("/v1/actions/check", headers=HEADERS, json={
        "workspace_id": "demo",
        "connector": "gmail",
        "capability": "messages.send",
        "risk": "send",
        "payload": {"to": "test@example.com", "subject": "Hello", "body": "Test"},
    })
    assert response.status_code == 200
    assert response.json()["requires_approval"] is True
