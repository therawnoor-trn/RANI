"""SMTP delivery for account verification and password recovery."""
import smtplib
from email.message import EmailMessage
from app.core.config import settings

def send_account_email(recipient: str, subject: str, body: str) -> bool:
    if not all((settings.smtp_host, settings.smtp_from)):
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
            if settings.smtp_username:
                client.login(settings.smtp_username, settings.smtp_password)
            client.send_message(message)
        return True
    except (OSError, smtplib.SMTPException):
        return False
