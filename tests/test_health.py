from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from app.api.routes import health as health_route
from app.main import app


class HealthyConnection:
    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc, tb):
        return False

    def execute(self, statement):
        assert str(statement) == "SELECT 1"
        return 1


class HealthyEngine:
    def connect(self):
        return HealthyConnection()


class BrokenEngine:
    def connect(self):
        raise OperationalError("connect", {}, RuntimeError("private connection detail"))


def test_health_is_liveness_and_does_not_require_database(monkeypatch):
    monkeypatch.setattr(health_route, "engine", BrokenEngine())
    response = TestClient(app).get("/health")
    assert response.status_code == 200
    assert response.json() == {"status": "ok", "service": "rani-api"}


def test_ready_returns_200_when_database_probe_succeeds(monkeypatch):
    monkeypatch.setattr(health_route, "engine", HealthyEngine())
    response = TestClient(app).get("/ready")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ready", "service": "rani-api", "checks": {"database": "ok"}
    }


def test_ready_returns_sanitized_503_when_database_is_unavailable(monkeypatch):
    monkeypatch.setattr(health_route, "engine", BrokenEngine())
    response = TestClient(app).get("/ready")
    assert response.status_code == 503
    assert response.json() == {
        "detail": {"status": "not_ready", "dependency": "database"}
    }
    assert "private connection detail" not in response.text


class WorkerQuery:
    def __init__(self, heartbeat):
        self.heartbeat = heartbeat

    def where(self, *args):
        return self

    def order_by(self, *args):
        return self

    def limit(self, count):
        return self


class WorkerScalars:
    def __init__(self, heartbeat):
        self.heartbeat = heartbeat

    def first(self):
        return self.heartbeat


class WorkerDB:
    def __init__(self, heartbeat):
        self.heartbeat = heartbeat
        self.closed = False

    def scalars(self, statement):
        return WorkerScalars(self.heartbeat)

    def close(self):
        self.closed = True


def test_worker_ready_returns_200_for_recent_healthy_heartbeat(monkeypatch):
    from datetime import datetime, timezone
    from types import SimpleNamespace
    db = WorkerDB(SimpleNamespace(last_seen_at=datetime.now(timezone.utc), metadata_json={"last_cycle_status": "healthy"}))
    monkeypatch.setattr(health_route, "SessionLocal", lambda: db)
    response = TestClient(app).get("/ready/worker")
    assert response.status_code == 200
    assert response.json()["checks"]["heartbeat"] == "recent"
    assert db.closed


def test_worker_ready_returns_503_when_heartbeat_is_missing(monkeypatch):
    db = WorkerDB(None)
    monkeypatch.setattr(health_route, "SessionLocal", lambda: db)
    response = TestClient(app).get("/ready/worker")
    assert response.status_code == 503
    assert response.json()["detail"]["reason"] == "heartbeat_missing"
    assert db.closed


def test_worker_ready_returns_503_when_heartbeat_is_stale(monkeypatch):
    from datetime import datetime, timedelta, timezone
    from types import SimpleNamespace
    db = WorkerDB(SimpleNamespace(last_seen_at=datetime.now(timezone.utc) - timedelta(minutes=5), metadata_json={"last_cycle_status": "healthy"}))
    monkeypatch.setattr(health_route, "SessionLocal", lambda: db)
    response = TestClient(app).get("/ready/worker")
    assert response.status_code == 503
    assert response.json()["detail"]["reason"] == "stale_heartbeat"
    assert db.closed


def test_worker_ready_returns_503_after_failed_cycle(monkeypatch):
    from datetime import datetime, timezone
    from types import SimpleNamespace
    db = WorkerDB(SimpleNamespace(last_seen_at=datetime.now(timezone.utc), metadata_json={"last_cycle_status": "failed"}))
    monkeypatch.setattr(health_route, "SessionLocal", lambda: db)
    response = TestClient(app).get("/ready/worker")
    assert response.status_code == 503
    assert response.json()["detail"]["reason"] == "cycle_failed"
    assert db.closed


def test_worker_ready_sanitizes_database_failure(monkeypatch):
    class BrokenWorkerDB(WorkerDB):
        def scalars(self, statement):
            raise OperationalError("select", {}, RuntimeError("private database detail"))
    db = BrokenWorkerDB(None)
    monkeypatch.setattr(health_route, "SessionLocal", lambda: db)
    response = TestClient(app).get("/ready/worker")
    assert response.status_code == 503
    assert response.json()["detail"] == {"status": "not_ready", "dependency": "database"}
    assert "private database detail" not in response.text
    assert db.closed
