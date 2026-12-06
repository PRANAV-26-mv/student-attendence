from datetime import datetime, timezone
from email.message import EmailMessage
import smtplib
from app.core.config import get_settings

# Captures outbound emails when EMAIL_DEV_OUTBOX=true (for tests & local inspection without leaking to logs)
DEV_EMAIL_OUTBOX: list[dict[str, str]] = []


def send_email_message(to_email: str, subject: str, body: str) -> bool:
    settings = get_settings()
    if settings.SMTP_HOST and settings.SMTP_USERNAME and settings.SMTP_PASSWORD:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = settings.SMTP_FROM_EMAIL
        msg["To"] = to_email
        msg.set_content(body)
        try:
            with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT, timeout=10) as server:
                server.starttls()
                server.login(settings.SMTP_USERNAME, settings.SMTP_PASSWORD)
                server.send_message(msg)
            return True
        except Exception:
            return False

    if settings.EMAIL_DEV_OUTBOX:
        DEV_EMAIL_OUTBOX.append(
            {
                "to": to_email,
                "subject": subject,
                "body": body,
                "sent_at": datetime.now(timezone.utc).isoformat(),
            }
        )
        return True
    return False
