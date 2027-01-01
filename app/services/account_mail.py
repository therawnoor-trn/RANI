"""HTTPS-first transactional email delivery through Brevo, with SMTP fallback for local setups."""
import json
import logging
import smtplib
from email.message import EmailMessage
from email.utils import parseaddr
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

from app.core.config import settings

logger = logging.getLogger(__name__)


def send_account_email(recipient: str, subject: str, body: str) -> bool:
    # Railway environments may not permit outbound SMTP. Brevo's HTTPS API
    # uses standard port 443 and avoids blocking auth requests on SMTP timeouts.
    if settings.brevo_api_key:
        sender_name, sender_email = parseaddr(settings.smtp_from)
        if not sender_email:
            logger.error("Account email delivery skipped: SMTP_FROM must contain a verified sender address")
            return False
        payload = {
            "sender": {"name": sender_name or "RANI", "email": sender_email},
            "to": [{"email": recipient}],
            "subject": subject,
            "textContent": body,
        }
        request = Request(
            "https://api.brevo.com/v3/smtp/email",
            data=json.dumps(payload).encode("utf-8"),
            headers={
                "accept": "application/json",
                "api-key": settings.brevo_api_key,
                "content-type": "application/json",
            },
            method="POST",
        )
        try:
            with urlopen(request, timeout=8) as response:
                return 200 <= response.status < 300
        except (HTTPError, URLError, TimeoutError, OSError):
            logger.exception("Account email delivery failed through Brevo HTTPS API")
            return False

    if not all((settings.smtp_host, settings.smtp_from, settings.smtp_username, settings.smtp_password)):
        logger.error("Account email delivery is not configured: set BREVO_API_KEY or SMTP credentials")
        return False
    message = EmailMessage()
    message["From"] = settings.smtp_from
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=8) as client:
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
