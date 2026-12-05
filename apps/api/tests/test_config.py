from app.config import to_asyncpg_url

NEON = (
    "postgresql://u:p@ep-x-pooler.c-9.us-east-2.aws.neon.tech/neondb"
    "?sslmode=require&channel_binding=require"
)


def test_pooled_url_converted_for_asyncpg() -> None:
    url = to_asyncpg_url(NEON)
    assert url.startswith("postgresql+asyncpg://")
    assert "ep-x-pooler." in url
    assert "ssl=require" in url
    assert "sslmode" not in url
    assert "channel_binding" not in url


def test_direct_url_strips_pooler() -> None:
    url = to_asyncpg_url(NEON, direct=True)
    assert "-pooler" not in url
    assert "ep-x.c-9.us-east-2.aws.neon.tech" in url


def test_no_ssl_when_not_requested() -> None:
    assert "ssl=" not in to_asyncpg_url("postgresql://u:p@localhost/db")
