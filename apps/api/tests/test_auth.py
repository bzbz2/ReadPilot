import time

import jwt
import pytest
from cryptography.hazmat.primitives.asymmetric import rsa
from fastapi import HTTPException

from app.auth import verify_token

ISSUER = "https://test.clerk.accounts.dev"
ORIGINS = ["http://localhost:3000"]
_private = rsa.generate_private_key(public_exponent=65537, key_size=2048)
KEYS = {
    "k1": jwt.PyJWK.from_dict(
        {
            **jwt.algorithms.RSAAlgorithm.to_jwk(_private.public_key(), as_dict=True),
            "kid": "k1",
            "alg": "RS256",
        }
    )
}


def make_token(**overrides: object) -> str:
    now = int(time.time())
    claims = {
        "sub": "user_1",
        "iss": ISSUER,
        "iat": now,
        "exp": now + 60,
        "azp": "http://localhost:3000",
        **overrides,
    }
    return jwt.encode(claims, _private, algorithm="RS256", headers={"kid": "k1"})


def test_valid_token_returns_claims() -> None:
    assert verify_token(make_token(), KEYS, ISSUER, ORIGINS)["sub"] == "user_1"


@pytest.mark.parametrize(
    "overrides",
    [
        {"exp": int(time.time()) - 60},  # expired
        {"iss": "https://evil.example"},  # wrong issuer
        {"azp": "https://evil.example"},  # issued for another site
    ],
)
def test_bad_tokens_rejected(overrides: dict) -> None:
    with pytest.raises(HTTPException) as e:
        verify_token(make_token(**overrides), KEYS, ISSUER, ORIGINS)
    assert e.value.status_code == 401


def test_token_signed_by_other_key_rejected() -> None:
    other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
    token = jwt.encode(
        {"sub": "user_1", "iss": ISSUER, "iat": 1, "exp": 2**31},
        other,
        algorithm="RS256",
        headers={"kid": "k1"},
    )
    with pytest.raises(HTTPException):
        verify_token(token, KEYS, ISSUER, ORIGINS)


class _FakeDB:
    def __init__(self) -> None:
        self.executed = 0

    async def execute(self, stmt: object) -> int:
        self.executed += 1
        return 1


def _settings(**values: str) -> object:
    from app.config import Settings

    base = {"database_url": "postgresql://u:p@h/db", "clerk_jwks_url": "", "clerk_issuer": ""}
    return Settings(_env_file=None, **{**base, **values})  # type: ignore[arg-type]


async def test_dev_user_used_when_clerk_not_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.auth as auth

    monkeypatch.setattr(auth, "get_settings", lambda: _settings(dev_user_id="dev_test_1"))
    db = _FakeDB()
    assert await auth.current_user(db) == "dev_test_1"  # type: ignore[arg-type]
    assert db.executed == 1  # users row created


async def test_no_clerk_and_no_dev_user_is_503(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.auth as auth

    monkeypatch.setattr(auth, "get_settings", lambda: _settings())
    with pytest.raises(HTTPException) as e:
        await auth.current_user(_FakeDB())  # type: ignore[arg-type]
    assert e.value.status_code == 503


async def test_dev_user_ignored_when_clerk_configured(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.auth as auth

    s = _settings(dev_user_id="dev", clerk_jwks_url="https://x/jwks", clerk_issuer="https://x")
    monkeypatch.setattr(auth, "get_settings", lambda: s)
    with pytest.raises(HTTPException) as e:
        await auth.current_user(_FakeDB())  # type: ignore[arg-type]  # no token
    assert e.value.status_code == 401


class _RecordingDB:
    def __init__(self) -> None:
        self.sql: list[tuple[str, list[str | None]]] = []

    async def execute(self, stmt: object) -> int:
        from app.db import compile_stmt

        self.sql.append(compile_stmt(stmt))  # type: ignore[arg-type]
        return 1


async def test_email_saved_when_token_has_it(monkeypatch: pytest.MonkeyPatch) -> None:
    import app.auth as auth

    monkeypatch.setattr(auth, "_known_users", set())
    db = _RecordingDB()
    await auth._ensure_user(db, "user_e1", "")  # type: ignore[arg-type]
    await auth._ensure_user(db, "user_e1", "reader@example.com")  # type: ignore[arg-type]
    await auth._ensure_user(db, "user_e1", "reader@example.com")  # type: ignore[arg-type]
    assert len(db.sql) == 2  # third call is cached
    assert "DO NOTHING" in db.sql[0][0]
    sql, params = db.sql[1]
    assert "ON CONFLICT (id) DO UPDATE SET email" in sql
    assert "reader@example.com" in params
