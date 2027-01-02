from threading import Event

from fastapi.testclient import TestClient

from app.main import app


def test_webhook_worker_lifecycle_starts_and_stops_when_enabled(monkeypatch):
    from app.services import webhook_worker

    started = Event()
    stopped = Event()

    def fake_run(stop_event=None):
        started.set()
        stop_event.wait(timeout=2)
        stopped.set()

    monkeypatch.setattr(webhook_worker, "run", fake_run)
    monkeypatch.setenv("RANI_WEBHOOK_WORKER_ENABLED", "true")

    with TestClient(app):
        assert started.wait(timeout=1), "webhook worker did not start during app lifespan"

    assert stopped.wait(timeout=1), "webhook worker did not receive shutdown"
