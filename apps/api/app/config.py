from functools import lru_cache
from pathlib import Path
from typing import Literal
from urllib.parse import parse_qsl, urlencode, urlsplit, urlunsplit

from pydantic_settings import BaseSettings, SettingsConfigDict

# Repo-root .env (apps/api/app/config.py -> ../../../.env)
ROOT_ENV = Path(__file__).resolve().parents[3] / ".env"

# libpq-only params that asyncpg rejects
_LIBPQ_ONLY_PARAMS = {"sslmode", "channel_binding"}


def to_asyncpg_url(url: str, *, direct: bool = False) -> str:
    """Convert a libpq/Neon URL into a SQLAlchemy asyncpg URL.

    - Swaps scheme to postgresql+asyncpg
    - Replaces sslmode/channel_binding with asyncpg's `ssl=require`
    - direct=True strips Neon's `-pooler` host suffix (use for migrations)
    """
    parts = urlsplit(url)
    scheme = "postgresql+asyncpg"
    netloc = parts.netloc.replace("-pooler.", ".") if direct else parts.netloc
    query = dict(parse_qsl(parts.query))
    needs_ssl = query.get("sslmode", "") in {"require", "verify-ca", "verify-full"}
    query = {k: v for k, v in query.items() if k not in _LIBPQ_ONLY_PARAMS}
    if needs_ssl and "ssl" not in query:
        query["ssl"] = "require"
    return urlunsplit((scheme, netloc, parts.path, urlencode(query), parts.fragment))


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=ROOT_ENV, extra="ignore")

    database_url: str
    # neon_http: queries over Neon's HTTPS SQL endpoint (port 443, works behind
    #            corporate proxies). asyncpg: direct TCP 5432 (lower latency).
    db_driver: Literal["neon_http", "asyncpg"] = "neon_http"

    clerk_jwks_url: str = ""
    clerk_issuer: str = ""
    clerk_webhook_secret: str = ""
    # Local development only: with no Clerk settings, every request acts as this user id.
    # Ignored when Clerk is configured. Never set it on a deployed server.
    dev_user_id: str = ""

    openai_api_key: str = ""
    model_chat: str = ""
    model_small: str = ""
    model_vision: str = ""
    model_embed: str = "text-embedding-3-small"
    model_stt: str = ""
    model_tts: str = ""
    tts_voice: str = ""

    pinecone_api_key: str = ""
    pinecone_index: str = "readpilot"

    r2_account_id: str = ""
    r2_access_key_id: str = ""
    r2_secret_access_key: str = ""
    r2_bucket: str = "readpilot-dev"

    smtp_host: str = ""
    smtp_port: int = 587
    smtp_user: str = ""
    smtp_password: str = ""
    brief_from_email: str = ""
    brief_reply_to: str = ""
    admin_email: str = ""

    internal_job_token: str = ""
    web_origins: str = "http://localhost:3000"

    @property
    def neon_sql_endpoint(self) -> str:
        host = urlsplit(self.database_url).hostname or ""
        return f"https://{host}/sql"

    @property
    def async_database_url(self) -> str:
        return to_asyncpg_url(self.database_url)

    @property
    def migration_database_url(self) -> str:
        return to_asyncpg_url(self.database_url, direct=True)

    @property
    def cors_origins(self) -> list[str]:
        return [o.strip() for o in self.web_origins.split(",") if o.strip()]


@lru_cache
def get_settings() -> Settings:
    return Settings()  # type: ignore[call-arg]
