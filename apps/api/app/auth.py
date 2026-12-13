"""Clerk login: verify the session JWT sent as `Authorization: Bearer <token>`.

Routes take `user: CurrentUser` and get the Clerk user id ("user_2abc..."). The first
time a user is seen, a `users` row is created so foreign keys work.
"""

import ssl
import time
from typing import Annotated, Any

import httpx
import jwt
import truststore
from fastapi import Depends, Header, HTTPException, status
from sqlalchemy.dialects.postgresql import insert

from app.config import get_settings
from app.db import Database, get_db
from app.models import User

_JWKS_TTL_SECONDS = 3600
_keys: dict[str, jwt.PyJWK] = {}
_keys_fetched_at = 0.0
_known_users: set[str] = set()


def _unauthorized(detail: str = "Not signed in") -> HTTPException:
    return HTTPException(status.HTTP_401_UNAUTHORIZED, detail, {"WWW-Authenticate": "Bearer"})


async def _load_keys(force: bool = False) -> dict[str, jwt.PyJWK]:
    global _keys, _keys_fetched_at
    if _keys and not force and time.time() - _keys_fetched_at < _JWKS_TTL_SECONDS:
        return _keys
    ctx = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
    async with httpx.AsyncClient(verify=ctx, timeout=10.0, trust_env=True) as client:
        resp = await client.get(get_settings().clerk_jwks_url)
        resp.raise_for_status()
    _keys = {k.key_id: k for k in jwt.PyJWKSet.from_dict(resp.json()).keys if k.key_id}
    _keys_fetched_at = time.time()
    return _keys


def verify_token(
    token: str, keys: dict[str, jwt.PyJWK], issuer: str, allowed_origins: list[str]
) -> dict[str, Any]:
    """Return the token's claims, or raise HTTPException 401."""
    try:
        kid = jwt.get_unverified_header(token).get("kid")
        key = keys.get(kid or "")
        if key is None:
            raise _unauthorized("Unknown signing key")
        claims: dict[str, Any] = jwt.decode(
            token,
            key.key,
            algorithms=["RS256"],
            issuer=issuer,
            leeway=5,
            options={"require": ["exp", "iat", "sub", "iss"]},
        )
    except jwt.PyJWTError as e:
        raise _unauthorized("Invalid or expired token") from e
    # Clerk sets azp to the site that requested the token
    azp = claims.get("azp")
    if azp and azp not in allowed_origins:
        raise _unauthorized("Token issued for another site")
    return claims


async def current_user(
    db: Annotated[Database, Depends(get_db)],
    authorization: Annotated[str | None, Header()] = None,
) -> str:
    settings = get_settings()
    if not settings.clerk_jwks_url or not settings.clerk_issuer:
        # Local development without Clerk: act as one fixed user. Ignored once Clerk is set.
        if settings.dev_user_id:
            await _ensure_user(db, settings.dev_user_id, "")
            return settings.dev_user_id
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "Login is not configured")
    if not authorization or not authorization.lower().startswith("bearer "):
        raise _unauthorized()
    token = authorization[7:].strip()

    try:
        kid = jwt.get_unverified_header(token).get("kid")
    except jwt.PyJWTError as e:
        raise _unauthorized("Invalid or expired token") from e
    keys = await _load_keys()
    if kid and kid not in keys:  # Clerk rotated its keys
        keys = await _load_keys(force=True)
    claims = verify_token(token, keys, settings.clerk_issuer, settings.cors_origins)

    user_id: str = claims["sub"]
    await _ensure_user(db, user_id, claims.get("email") or "")
    return user_id


async def _ensure_user(db: Database, user_id: str, email: str) -> None:
    """Create the users row the first time a user is seen; keep the email current when the
    token carries one (the `email` claim is added in Clerk's session-token settings)."""
    key = f"{user_id}\n{email}"
    if key in _known_users:
        return
    stmt = insert(User).values(id=user_id, email=email)
    if email:
        stmt = stmt.on_conflict_do_update(
            index_elements=["id"],
            set_={"email": stmt.excluded.email},
            where=User.email != stmt.excluded.email,
        )
    else:
        stmt = stmt.on_conflict_do_nothing(index_elements=["id"])
    await db.execute(stmt)
    _known_users.add(key)


CurrentUser = Annotated[str, Depends(current_user)]
