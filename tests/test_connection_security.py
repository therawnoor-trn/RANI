import time
import pytest
from fastapi import HTTPException
from app.core.config import settings
from app.services.oauth_state import issue_state, read_state
from app.services.secret_store import encrypt_secret, decrypt_secret


def test_oauth_state_round_trip():
    state = issue_state("workspace-1", "user-1")
    assert read_state(state) == ("workspace-1", "user-1")


def test_oauth_state_tampering_is_rejected():
    state = issue_state("workspace-1", "user-1") + "x"
    with pytest.raises(HTTPException):
        read_state(state)


def test_oauth_state_expiry_is_rejected(monkeypatch):
    state = issue_state("workspace-1", "user-1")
    import app.services.oauth_state as oauth
    monkeypatch.setattr(oauth.time, "time", lambda: int(time.time()) + 601)
    with pytest.raises(HTTPException):
        read_state(state)


def test_secret_encryption_round_trip(monkeypatch):
    from cryptography.fernet import Fernet
    monkeypatch.setattr(settings, "credential_encryption_key", Fernet.generate_key().decode())
    encrypted = encrypt_secret("provider-secret")
    assert encrypted != "provider-secret"
    assert decrypt_secret(encrypted) == "provider-secret"
