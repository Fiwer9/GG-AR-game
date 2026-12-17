import hashlib
import secrets
import smtplib
import ssl
from datetime import timedelta
from email.message import EmailMessage

from app.core.config import settings
from app.core.errors import AppError
from app.core.security import hash_password
from app.utils.time import utcnow


def digest(value: str) -> str:
    return hashlib.sha256(value.encode()).hexdigest()


def invite():
    return secrets.token_urlsafe(16), utcnow() + timedelta(hours=24)


def set_password(user, password):
    user.password_hash = hash_password(password)
    user.temporary_used = False
    user.token_version += 1
    user.reset_hash = user.reset_until = user.temporary_until = None


def send_mail(to: str, subject: str, body: str):
    if not settings.smtp_host or not settings.smtp_sender:
        raise AppError(503, "MAIL_UNAVAILABLE", "Настройте SMTP_HOST и SMTP_SENDER")
    message = EmailMessage()
    message["From"], message["To"], message["Subject"] = settings.smtp_sender, to, subject
    message.set_content(body)
    try:
        with smtplib.SMTP(settings.smtp_host, settings.smtp_port, timeout=10) as server:
            if settings.smtp_starttls:
                server.starttls(context=ssl.create_default_context())
            if settings.smtp_user:
                server.login(settings.smtp_user, settings.smtp_password)
            server.send_message(message)
    except (OSError, smtplib.SMTPException) as exc:
        raise AppError(503, "MAIL_UNAVAILABLE", "Не удалось отправить письмо") from exc
