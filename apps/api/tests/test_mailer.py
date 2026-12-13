from typing import Any

import pytest

from app import mailer
from app.config import Settings


def _settings(**over: Any) -> Settings:
    base: dict[str, Any] = {
        "database_url": "postgresql://u:p@h/db",
        "smtp_host": "smtp.example.com",
        "smtp_port": 587,
        "smtp_user": "user",
        "smtp_password": "pw",
        "brief_from_email": "ReadPilot <brief@example.com>",
        "brief_reply_to": "",
    }
    base.update(over)
    return Settings(_env_file=None, **base)  # type: ignore[call-arg]


class FakeSMTP:
    instances: list["FakeSMTP"] = []

    def __init__(self, host: str, port: int, timeout: int = 0, context: Any = None) -> None:
        self.host, self.port, self.calls, self.sent = host, port, [], []
        FakeSMTP.instances.append(self)

    def __enter__(self) -> "FakeSMTP":
        return self

    def __exit__(self, *a: Any) -> None:
        self.calls.append("quit")

    def starttls(self, context: Any = None) -> None:
        self.calls.append("starttls")

    def login(self, user: str, pw: str) -> None:
        self.calls.append(("login", user))

    def send_message(self, msg: Any) -> None:
        self.sent.append(msg)


@pytest.fixture(autouse=True)
def fake_smtp(monkeypatch: pytest.MonkeyPatch) -> None:
    FakeSMTP.instances = []
    monkeypatch.setattr(mailer.smtplib, "SMTP", FakeSMTP)
    monkeypatch.setattr(mailer.smtplib, "SMTP_SSL", FakeSMTP)


def _use(monkeypatch: pytest.MonkeyPatch, **over: Any) -> None:
    s = _settings(**over)
    monkeypatch.setattr(mailer, "get_settings", lambda: s)


async def test_sends_with_starttls_and_login(monkeypatch: pytest.MonkeyPatch) -> None:
    _use(monkeypatch)
    await mailer.send_email("reader@example.com", "Your brief", "hello", "<p>hello</p>")
    srv = FakeSMTP.instances[0]
    assert (srv.host, srv.port) == ("smtp.example.com", 587)
    assert srv.calls == ["starttls", ("login", "user"), "quit"]
    msg = srv.sent[0]
    assert msg["To"] == "reader@example.com"
    assert msg["From"] == "ReadPilot <brief@example.com>"
    assert msg["Reply-To"] is None
    assert msg.get_body(("html",)).get_content().strip() == "<p>hello</p>"


async def test_port_465_uses_ssl_without_starttls(monkeypatch: pytest.MonkeyPatch) -> None:
    _use(monkeypatch, smtp_port=465, brief_reply_to="help@example.com")
    await mailer.send_email("reader@example.com", "Hi", "text")
    srv = FakeSMTP.instances[0]
    assert "starttls" not in srv.calls
    assert srv.sent[0]["Reply-To"] == "help@example.com"


async def test_not_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    _use(monkeypatch, smtp_host="")
    with pytest.raises(mailer.EmailNotConfigured):
        await mailer.send_email("reader@example.com", "Hi", "text")


BAD = [("a@b.com\nBcc: x@y.com", "Hi"), ("a@b.com", "Hi\r\nBcc: x")]


@pytest.mark.parametrize(("to", "subject"), BAD)
async def test_header_injection_rejected(
    monkeypatch: pytest.MonkeyPatch, to: str, subject: str
) -> None:
    _use(monkeypatch)
    with pytest.raises(ValueError):
        await mailer.send_email(to, subject, "text")
    assert FakeSMTP.instances == []
