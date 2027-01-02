from email.message import EmailMessage
from unittest.mock import patch

import smtplib

from app.core.config import settings
from app.services.account_mail import send_account_email


def configure_smtp(monkeypatch):
    monkeypatch.setattr(settings, "brevo_api_key", "")
    monkeypatch.setattr(settings, "smtp_host", "smtp-relay.brevo.com")
    monkeypatch.setattr(settings, "smtp_port", 587)
    monkeypatch.setattr(settings, "smtp_username", "smtp-login")
    monkeypatch.setattr(settings, "smtp_password", "smtp-secret")
    monkeypatch.setattr(settings, "smtp_from", "accounts@mail.example.com")
    monkeypatch.setattr(settings, "smtp_starttls", True)


def test_account_email_uses_authenticated_starttls(monkeypatch):
    configure_smtp(monkeypatch)
    with patch("app.services.account_mail.smtplib.SMTP") as smtp:
        client = smtp.return_value.__enter__.return_value
        assert send_account_email("person@example.com", "Verify RANI", "https://app.example.com/verify")
        smtp.assert_called_once_with("smtp-relay.brevo.com", 587, timeout=8)
        client.ehlo.assert_called()
        client.starttls.assert_called_once_with()
        assert client.ehlo.call_count == 2
        client.login.assert_called_once_with("smtp-login", "smtp-secret")
        sent = client.send_message.call_args.args[0]
        assert isinstance(sent, EmailMessage)
        assert sent["From"] == "accounts@mail.example.com"
        assert sent["To"] == "person@example.com"
        assert sent["Subject"] == "Verify RANI"


def test_account_email_refuses_missing_smtp_credentials(monkeypatch):
    configure_smtp(monkeypatch)
    monkeypatch.setattr(settings, "smtp_password", "")
    with patch("app.services.account_mail.smtplib.SMTP") as smtp:
        assert not send_account_email("person@example.com", "Verify RANI", "body")
        smtp.assert_not_called()


def test_account_email_reports_authentication_failure(monkeypatch):
    configure_smtp(monkeypatch)
    with patch("app.services.account_mail.smtplib.SMTP") as smtp:
        client = smtp.return_value.__enter__.return_value
        client.login.side_effect = smtplib.SMTPAuthenticationError(535, b"authentication failed")
        assert not send_account_email("person@example.com", "Verify RANI", "body")
        client.send_message.assert_not_called()

import json
from io import BytesIO
from urllib.error import HTTPError


def test_account_email_uses_brevo_https_api(monkeypatch):
    captured = {}

    class Response:
        status = 201

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    def fake_urlopen(request, timeout):
        captured["url"] = request.full_url
        captured["headers"] = dict(request.header_items())
        captured["payload"] = json.loads(request.data.decode("utf-8"))
        captured["timeout"] = timeout
        return Response()

    monkeypatch.setattr(settings, "brevo_api_key", "test-api-key")
    monkeypatch.setattr(settings, "smtp_from", "RANI <verified@example.com>")
    monkeypatch.setattr("app.services.account_mail.urlopen", fake_urlopen)

    assert send_account_email("person@example.com", "Reset", "Use this link")
    assert captured["url"] == "https://api.brevo.com/v3/smtp/email"
    assert captured["headers"]["Api-key"] == "test-api-key"
    assert captured["payload"]["sender"] == {"name": "RANI", "email": "verified@example.com"}
    assert captured["payload"]["to"] == [{"email": "person@example.com"}]
    assert captured["timeout"] == 8


def test_account_email_reports_brevo_api_failure(monkeypatch):
    def fail_urlopen(request, timeout):
        raise HTTPError(request.full_url, 401, "unauthorized", {}, BytesIO(b""))

    monkeypatch.setattr(settings, "brevo_api_key", "invalid-api-key")
    monkeypatch.setattr(settings, "smtp_from", "verified@example.com")
    monkeypatch.setattr("app.services.account_mail.urlopen", fail_urlopen)

    assert send_account_email("person@example.com", "Reset", "Use this link") is False
