"""Database access layer.

Services build queries with SQLAlchemy Core (`select(Book).where(...)`) and run them
through `Database`. Rows come back as plain dicts.

Two backends, chosen by DB_DRIVER:
- neon_http (default): Neon's HTTPS SQL endpoint over port 443. Works behind the
  corporate proxy that blocks Postgres port 5432. Each call is one HTTP request;
  `transaction()` sends a batch that Neon runs atomically.
- asyncpg: direct TCP via SQLAlchemy's async engine (lower latency, for hosts with
  5432 access, e.g. Render).
"""

import ssl
from collections.abc import Sequence
from typing import Any, Protocol
from uuid import uuid4

import httpx
import truststore
from sqlalchemy import TextClause, text
from sqlalchemy.dialects import postgresql
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine
from sqlalchemy.sql import Executable

from app.config import Settings, get_settings
from app.pg_types import encode_param, parse_value

Row = dict[str, Any]
_DIALECT = postgresql.asyncpg.dialect(paramstyle="numeric_dollar")  # type: ignore[attr-defined]


class DatabaseError(Exception):
    def __init__(self, message: str, code: str | None = None) -> None:
        super().__init__(message)
        self.code = code  # Postgres SQLSTATE, e.g. "23505" unique violation


def compile_stmt(stmt: Executable | str) -> tuple[str, list[str | None]]:
    """Compile a SQLAlchemy statement to ($n-placeholder SQL, text-encoded params)."""
    if isinstance(stmt, str):
        return stmt, []
    compiled = stmt.compile(dialect=_DIALECT, compile_kwargs={"render_postcompile": True})
    names = compiled.positiontup or []
    params = compiled.params
    binds = compiled.binds
    values: list[str | None] = []
    for name in names:
        bind = binds.get(name)
        values.append(encode_param(params[name], bind.type if bind is not None else None))
    return compiled.string, values


class Database(Protocol):
    async def fetch_all(self, stmt: Executable | str) -> list[Row]: ...
    async def fetch_one(self, stmt: Executable | str) -> Row | None: ...
    async def fetch_val(self, stmt: Executable | str) -> Any: ...
    async def execute(self, stmt: Executable | str) -> int: ...
    async def transaction(self, stmts: Sequence[Executable | str]) -> list[list[Row]]: ...
    async def close(self) -> None: ...


class _Base:
    async def fetch_all(self, stmt: Executable | str) -> list[Row]:
        return (await self.transaction([stmt]))[0]

    async def fetch_one(self, stmt: Executable | str) -> Row | None:
        rows = await self.fetch_all(stmt)
        return rows[0] if rows else None

    async def fetch_val(self, stmt: Executable | str) -> Any:
        row = await self.fetch_one(stmt)
        return next(iter(row.values())) if row else None

    async def execute(self, stmt: Executable | str) -> int:
        _, counts = await self._run([stmt])
        return counts[0]

    async def transaction(self, stmts: Sequence[Executable | str]) -> list[list[Row]]:
        rows, _ = await self._run(stmts)
        return rows

    async def _run(self, stmts: Sequence[Executable | str]) -> tuple[list[list[Row]], list[int]]:
        raise NotImplementedError


class NeonHttpDatabase(_Base):
    def __init__(self, settings: Settings) -> None:
        self._endpoint = settings.neon_sql_endpoint
        self._conn_string = settings.database_url
        # truststore: use the OS trust store (needed behind TLS-inspecting proxies)
        ctx = truststore.SSLContext(ssl.PROTOCOL_TLS_CLIENT)
        self._client = httpx.AsyncClient(verify=ctx, timeout=30.0, trust_env=True)

    async def _run(self, stmts: Sequence[Executable | str]) -> tuple[list[list[Row]], list[int]]:
        compiled = [compile_stmt(s) for s in stmts]
        headers = {
            "Neon-Connection-String": self._conn_string,
            "Neon-Raw-Text-Output": "true",
            "Neon-Array-Mode": "true",
        }
        if len(compiled) == 1:
            sql, params = compiled[0]
            body: dict[str, Any] = {"query": sql, "params": params}
        else:
            headers["Neon-Batch-Isolation-Level"] = "ReadCommitted"
            body = {"queries": [{"query": q, "params": p} for q, p in compiled]}

        resp = await self._client.post(self._endpoint, json=body, headers=headers)
        data = resp.json() if resp.content else {}
        if resp.status_code != 200:
            raise DatabaseError(data.get("message", resp.text), data.get("code"))

        results = data["results"] if "results" in data else [data]
        all_rows: list[list[Row]] = []
        counts: list[int] = []
        for res in results:
            fields = res.get("fields") or []
            names = [f["name"] for f in fields]
            oids = [f["dataTypeID"] for f in fields]
            all_rows.append(
                [
                    {n: parse_value(v, o) for n, v, o in zip(names, raw, oids, strict=True)}
                    for raw in res.get("rows") or []
                ]
            )
            counts.append(res.get("rowCount") or 0)
        return all_rows, counts

    async def close(self) -> None:
        await self._client.aclose()


class AsyncpgDatabase(_Base):
    def __init__(self, settings: Settings) -> None:
        # Neon's pooler is PgBouncer (transaction mode): no statement cache and unique
        # prepared-statement names to avoid collisions across server connections.
        self._engine: AsyncEngine = create_async_engine(
            settings.async_database_url,
            pool_pre_ping=True,
            pool_size=5,
            max_overflow=5,
            connect_args={
                "statement_cache_size": 0,
                "prepared_statement_name_func": lambda: f"__asyncpg_{uuid4()}__",
            },
        )

    async def _run(self, stmts: Sequence[Executable | str]) -> tuple[list[list[Row]], list[int]]:
        all_rows: list[list[Row]] = []
        counts: list[int] = []
        async with self._engine.begin() as conn:
            for s in stmts:
                stmt: Executable | TextClause = text(s) if isinstance(s, str) else s
                res = await conn.execute(stmt)  # type: ignore[arg-type]
                all_rows.append([dict(r._mapping) for r in res] if res.returns_rows else [])
                counts.append(max(res.rowcount, 0))
        return all_rows, counts

    async def close(self) -> None:
        await self._engine.dispose()


_db: Database | None = None


def get_db() -> Database:
    """Process-wide database (FastAPI dependency and job entrypoint)."""
    global _db
    if _db is None:
        s = get_settings()
        _db = NeonHttpDatabase(s) if s.db_driver == "neon_http" else AsyncpgDatabase(s)
    return _db


async def close_db() -> None:
    global _db
    if _db is not None:
        await _db.close()
        _db = None
