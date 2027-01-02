import hashlib
import base64
import pytest
from fastapi import HTTPException
from app.core.config import Settings
from app.services.oidc import pkce_challenge, state_digest, discover


def test_pkce_uses_s256_and_url_safe_encoding():
    verifier = "rani-test-verifier-with-enough-entropy"
    expected = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).decode().rstrip("=")
    assert pkce_challenge(verifier) == expected
    assert "=" not in pkce_challenge(verifier)


def test_state_is_stored_as_sha256_digest():
    assert state_digest("opaque-state") == hashlib.sha256(b"opaque-state").hexdigest()


def test_oidc_settings_require_all_credentials_together():
    with pytest.raises(ValueError, match="issuer, client ID, and client secret"):
        Settings(oidc_issuer="https://issuer.example", oidc_client_id="client")


def test_oidc_is_disabled_without_provider_configuration(monkeypatch):
    from app.services import oidc
    monkeypatch.setattr(oidc.settings, "oidc_issuer", "")
    monkeypatch.setattr(oidc.settings, "oidc_client_id", "")
    monkeypatch.setattr(oidc.settings, "oidc_client_secret", "")
    with pytest.raises(HTTPException) as exc:
        discover()
    assert exc.value.status_code == 503


def test_oidc_start_endpoint_is_registered_and_disabled_by_default():
    from fastapi.testclient import TestClient
    from app.main import app
    response = TestClient(app).get("/v1/auth/oidc/start", follow_redirects=False)
    assert response.status_code == 503
    assert "not configured" in response.json()["detail"]


def test_oidc_transaction_requires_browser_binding_column():
    from app.models.oidc import OIDCLoginTransaction
    assert "browser_binding_hash" in OIDCLoginTransaction.__table__.columns

@pytest.mark.parametrize("claims,accepted", [
    ({"aud": "rani-client", "azp": "rani-client", "sub": "user-1", "nonce": "n", "email_verified": True, "email": "u@example.com"}, True),
    ({"aud": "rani-client", "azp": "another-client", "sub": "user-1", "nonce": "n", "email_verified": True, "email": "u@example.com"}, False),
    ({"aud": ["rani-client", "other"], "azp": "rani-client", "sub": "user-1", "nonce": "n", "email_verified": True, "email": "u@example.com"}, True),
    ({"aud": ["rani-client", "other"], "sub": "user-1", "nonce": "n", "email_verified": True, "email": "u@example.com"}, False),
    ({"aud": "rani-client", "azp": "rani-client", "sub": " ", "nonce": "n", "email_verified": True, "email": "u@example.com"}, False),
    ({"aud": "rani-client", "azp": "rani-client", "sub": "user-1", "nonce": "n", "email_verified": True, "email": " "}, False),
    ({"aud": "rani-client", "azp": "rani-client", "sub": "s" * 256, "nonce": "n", "email_verified": True, "email": "u@example.com"}, False),
    ({"aud": "rani-client", "azp": "rani-client", "sub": "user-1", "nonce": "n", "email_verified": True, "email": "a" * 321}, False),
])
def test_oidc_claim_validation_rejects_conflicting_authorized_party_and_empty_identity(monkeypatch, claims, accepted):
    from app.services import oidc
    from types import SimpleNamespace

    class FakeResponse:
        def raise_for_status(self):
            pass
        def json(self):
            return {"id_token": "signed-token"}

    class FakeJWKClient:
        def __init__(self, *args, **kwargs):
            pass
        def get_signing_key_from_jwt(self, token):
            return SimpleNamespace(key="public-key")

    monkeypatch.setattr(oidc.httpx, "post", lambda *args, **kwargs: FakeResponse())
    monkeypatch.setattr(oidc, "PyJWKClient", FakeJWKClient)
    monkeypatch.setattr(oidc.jwt, "decode", lambda *args, **kwargs: claims)
    monkeypatch.setattr(oidc.settings, "oidc_client_id", "rani-client")
    metadata = {"token_endpoint": "https://issuer.example/token", "jwks_uri": "https://issuer.example/keys", "issuer": "https://issuer.example"}
    if accepted:
        assert oidc.exchange_and_verify(metadata, "code", "verifier", "n") == claims
    else:
        with pytest.raises(HTTPException) as exc:
            oidc.exchange_and_verify(metadata, "code", "verifier", "n")
        assert exc.value.status_code == 401


def test_oidc_handoff_uses_script_hash_instead_of_unsafe_inline_csp():
    from pathlib import Path
    source = (Path(__file__).resolve().parents[1] / "app/api/routes/auth.py").read_text()
    assert "script-src 'sha256-D8bn6h210xcqw719xwk6nnIRUHefocmT+xRsm6lNVnY='" in source
    assert "script-src 'unsafe-inline'" not in source


def test_oidc_will_not_auto_link_an_unverified_password_account():
    from app.api.routes.auth import _find_oidc_email_account
    from app.models.identity import User
    account = User(id="native-user", email="claimed@example.com", password_hash="stored-password-hash", email_verified_at=None)
    class FakeDB:
        def scalar(self, statement):
            return account
    with pytest.raises(HTTPException) as rejected:
        _find_oidc_email_account(FakeDB(), "claimed@example.com")
    assert rejected.value.status_code == 409
    assert "cannot be linked automatically" in rejected.value.detail


def test_oidc_can_find_an_already_verified_password_account_for_linking():
    from app.api.routes.auth import _find_oidc_email_account
    from app.models.identity import User
    from datetime import datetime, timezone
    account = User(id="verified-user", email="verified@example.com", password_hash="stored-password-hash", email_verified_at=datetime.now(timezone.utc))
    class FakeDB:
        def scalar(self, statement):
            return account
    assert _find_oidc_email_account(FakeDB(), "verified@example.com") is account
