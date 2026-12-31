from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROJECT = ROOT.parents[1]


def test_api_container_runs_as_non_root_user():
    dockerfile = (PROJECT / "apps/api/Dockerfile").read_text()
    assert "adduser --system --uid 10001" in dockerfile
    assert "USER rani" in dockerfile


def test_web_has_real_health_endpoint():
    route = (ROOT / "app/api/health/route.ts").read_text()
    compose = (PROJECT / "docker-compose.yml").read_text()
    assert 'service: "rani-web"' in route
    assert "/api/health" in compose
    assert "healthcheck:" in compose


def test_application_containers_use_init_process():
    compose = (PROJECT / "docker-compose.yml").read_text()
    assert compose.count("init: true") == 3
    assert "webhook-worker:" in compose
    assert '"app.services.webhook_worker"' in compose
