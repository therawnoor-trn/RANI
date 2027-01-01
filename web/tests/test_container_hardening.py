from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parent


def test_api_container_runs_as_non_root_user():
    dockerfile = (PROJECT / "Dockerfile").read_text()
    assert "adduser --system --uid 10001" in dockerfile
    assert "USER rani" in dockerfile


def test_web_has_real_health_endpoint_and_container_port():
    route = (ROOT / "app/api/health/route.ts").read_text()
    dockerfile = (ROOT / "Dockerfile").read_text()
    assert 'service: "rani-web"' in route
    assert "EXPOSE 3000" in dockerfile
    assert 'CMD ["node", "server.js"]' in dockerfile


def test_application_containers_use_signal_forwarding_entrypoints():
    api_dockerfile = (PROJECT / "Dockerfile").read_text()
    web_dockerfile = (ROOT / "Dockerfile").read_text()
    assert "exec uvicorn app.main:app" in api_dockerfile
    assert 'CMD ["node", "server.js"]' in web_dockerfile
