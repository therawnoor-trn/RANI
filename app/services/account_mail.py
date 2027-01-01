"""SMTP delivery for account verification and password recovery."""
import logging
import smtplib
from email.message import EmailMessage

from app.core.config import settings

logger = logging.getLogger(__name__)


def send_account_email(recipient: str, subject: str, body: str) -> bool:
    if not all((settings.smtp_host, settings.smtp_from, settings.smtp_username, settings.smtp_password)):
        return False
    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=12) as client:
            client.ehlo()
            if settings.smtp_starttls:
                client.starttls()
                client.ehlo()
            client.login(settings.smtp_username, settings.smtp_password)
            client.send_message(message)
        return True
    except (OSError, smtplib.SMTPException):
        logger.exception(
            "Account email delivery failed (smtp_host=%s smtp_port=%s)",
            settings.smtp_host,
            settings.smtp_port,
        )
        return False
