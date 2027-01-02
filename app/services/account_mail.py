"""Account email delivery through Brevo's HTTPS API, with SMTP fallback."""
import logging
import re
import smtplib
from email.message import EmailMessage

import httpx

from app.core.config import settings

logger = logging.getLogger(__name__)
BREVO_EMAIL_URL = "https://api.brevo.com/v3/smtp/email"


def _sender() -> dict[str, str]:
    value = settings.smtp_from.strip()
    match = re.fullmatch(r"\s*(.*?)\s*<([^<>]+)>\s*", value)
    if match:
        name, email = match.groups()
        return {"name": name.strip().strip('"'), "email": email.strip()}
    return {"email": value}


def send_account_email(recipient: str, subject: str, body: str) -> bool:
    if not settings.smtp_from:
        logger.error("Account email delivery is not configured: SMTP_FROM is empty")
        return False

    if settings.brevo_api_key:
        try:
            response = httpx.post(
                BREVO_EMAIL_URL,
                headers={
                    "accept": "application/json",
                    "api-key": settings.brevo_api_key,
                    "content-type": "application/json",
                },
                json={
                    "sender": _sender(),
                    "to": [{"email": recipient}],
                    "subject": subject,
                    "textContent": body,
                },
                timeout=10.0,
            )
            response.raise_for_status()
            logger.info("Account email accepted by Brevo API (status=%s)", response.status_code)
            return True
        except (httpx.HTTPError, ValueError):
            logger.exception("Account email delivery failed through Brevo HTTPS API")
            return False

    # Keep SMTP available for existing deployments until they are migrated to the API key.
    if not all((settings.smtp_host, settings.smtp_username, settings.smtp_password)):
        logger.error("Account email delivery is not configured: missing Brevo API key or SMTP credentials")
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
