import smtplib
from email.message import EmailMessage
from typing import Protocol

from app.config import Settings, get_settings


class Mailer(Protocol):
    def send_otp(self, to: str, code: str, ttl_minutes: int) -> None: ...

    def send_notice(self, to: str, subject: str, body: str) -> None: ...


class SmtpMailer:
    """Envía por SMTP. En desarrollo apunta a Mailpit (sin autenticación)."""

    def __init__(self, settings: Settings):
        self.s = settings

    def send_otp(self, to: str, code: str, ttl_minutes: int) -> None:
        self._send(
            to,
            f"Tu código de acceso: {code}",
            f"Tu código para entrar a Bienestar YT es: {code}\n\n"
            f"Vence en {ttl_minutes} minutos y solo se puede usar una vez.\n"
            "Si no lo pediste, ignora este correo.",
        )

    def send_notice(self, to: str, subject: str, body: str) -> None:
        self._send(to, subject, body)

    def _send(self, to: str, subject: str, body: str) -> None:
        msg = EmailMessage()
        msg["From"] = self.s.mail_from
        msg["To"] = to
        msg["Subject"] = subject
        msg.set_content(body)
        with smtplib.SMTP(self.s.smtp_host, self.s.smtp_port, timeout=10) as smtp:
            if self.s.smtp_starttls:
                smtp.starttls()
            if self.s.smtp_user:
                smtp.login(self.s.smtp_user, self.s.smtp_pass)
            smtp.send_message(msg)


def get_mailer() -> Mailer:
    return SmtpMailer(get_settings())
