from email.message import EmailMessage
import logging
import smtplib
import ssl

from conceptblocks.config import get_settings

logger = logging.getLogger(__name__)


def send_account_email(recipient: str, subject: str, body: str) -> None:
    settings = get_settings()
    if not settings.smtp_host:
        if settings.production:
            raise RuntimeError("Email delivery is not configured.")
        logger.info("Development email for %s:\n%s", recipient, body)
        return
    if not settings.email_from:
        raise RuntimeError("EMAIL_FROM must be configured when SMTP is enabled.")

    message = EmailMessage()
    message["From"] = settings.email_from
    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)
    context = ssl.create_default_context()
    if settings.smtp_port == 465:
        with smtplib.SMTP_SSL(
            settings.smtp_host,
            settings.smtp_port,
            timeout=15,
            context=context,
        ) as server:
            if settings.smtp_username:
                server.login(settings.smtp_username, settings.smtp_password or "")
            server.send_message(message)
        return
    with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=15) as server:
        server.starttls(context=context)
        if settings.smtp_username:
            server.login(settings.smtp_username, settings.smtp_password or "")
        server.send_message(message)
