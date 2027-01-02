from types import SimpleNamespace
from unittest.mock import patch

import httpx

from app.core.config import settings
from app.services import account_mail


def configure_api(monkeypatch):
    # The API key is provided by the staging service environment.
    monkeypatch.setattr(settings, "brevo_api_key", "test-brevo-key")
    monkeypatch.setattr(settings, "smtp_from", "RANI <hello@example.com>")


def test_account_email_uses_brevo_https_api(monkeypatch):
    configure_api(monkeypatch)
    calls = []

    def fake_post(url, **kwargs):
        calls.append((url, kwargs))
        return SimpleNamespace(status_code=201, raise_for_status=lambda: None)

    monkeypatch.setattr(account_mail.httpx, "post", fake_post)
    assert account_mail.send_account_email("person@example.com", "Reset password", "Use this link")
    url, kwargs = calls[0]
    assert url == account_mail.BREVO_EMAIL_URL
    assert kwargs["headers"]["api-key"] == "test-brevo-key"
    assert kwargs["json"] == {
        "sender": {"name": "RANI", "email": "hello@example.com"},
        "to": [{"email": "person@example.com"}],
        "subject": "Reset password",
        "textContent": "Use this link",
    }
    assert kwargs["timeout"] == 10.0


def test_brevo_http_failure_returns_false_without_smtp_fallback(monkeypatch):
    configure_api(monkeypatch)

    def fail_post(*args, **kwargs):
        request = httpx.Request("POST", account_mail.BREVO_EMAIL_URL)
        response = httpx.Response(401, request=request)
        raise httpx.HTTPStatusError("unauthorized", request=request, response=response)

    monkeypatch.setattr(account_mail.httpx, "post", fail_post)
    with patch("app.services.account_mail.smtplib.SMTP") as smtp:
        assert account_mail.send_account_email("person@example.com", "Reset password", "Use this link") is False
        smtp.assert_not_called()


def test_missing_sender_fails_closed(monkeypatch):
    monkeypatch.setattr(settings, "smtp_from", "")
    monkeypatch.setattr(settings, "brevo_api_key", "test-brevo-key")
    assert account_mail.send_account_email("person@example.com", "Reset password", "Use this link") is False
