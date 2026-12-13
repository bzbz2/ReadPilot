"""Send email through the SMTP server in `.env` (SMTP_HOST/PORT/USER/PASSWORD).

Port 465 uses TLS from the start; any other port upgrades with STARTTLS. The From address is
BRIEF_FROM_EMAIL. smtplib is blocking, so sending runs in a worker thread.
"""

import asyncio
import smtplib
import ssl
from email.message import EmailMessage

from app.config import get_settings

TIMEOUT = 30


class EmailNotConfigured(RuntimeError):
    pass


def build_message(to: str, subject: str, text: str, html: str | None = None) -> EmailMessage:
    s = get_settings()
    if not s.smtp_host or not s.brief_from_email:
        raise EmailNotConfigured("SMTP_HOST and BRIEF_FROM_EMAIL must be set")
    if any(c in v for v in (to, subject) for c in "\r\n"):
        raise ValueError("Line breaks are not allowed in the recipient or subject")
    msg = EmailMessage()
    msg["From"] = s.brief_from_email
    msg["To"] = to
    msg["Subject"] = subject
    if s.brief_reply_to:
        msg["Reply-To"] = s.brief_reply_to
    msg.set_content(text)
    if html is not None:
        msg.add_alternative(html, subtype="html")
    return msg


def _send(msg: EmailMessage) -> None:
    s = get_settings()
    ctx = ssl.create_default_context()
    if s.smtp_port == 465:
        server: smtplib.SMTP = smtplib.SMTP_SSL(
            s.smtp_host, s.smtp_port, timeout=TIMEOUT, context=ctx
        )
    else:
        server = smtplib.SMTP(s.smtp_host, s.smtp_port, timeout=TIMEOUT)
    with server:
        if s.smtp_port != 465:
            server.starttls(context=ctx)
        if s.smtp_user:
            server.login(s.smtp_user, s.smtp_password)
        server.send_message(msg)


async def send_email(to: str, subject: str, text: str, html: str | None = None) -> None:
    msg = build_message(to, subject, text, html)
    await asyncio.to_thread(_send, msg)
