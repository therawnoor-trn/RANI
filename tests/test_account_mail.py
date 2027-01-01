from email.message import EmailMessage
from unittest.mock import patch

import smtplib

from app.core.config import settings
from app.services.account_mail import send_account_email


def configure_smtp(monkeypatch):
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
        smtp.assert_called_once_with("smtp-relay.brevo.com", 587, timeout=12)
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
