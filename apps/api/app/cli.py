"""Operational CLI.

    uv run python -m app.cli migrate          # apply pending Alembic migrations
    uv run python -m app.cli migrate --dry    # print the SQL only
    uv run python -m app.cli current          # show applied revision

Migrations are rendered by Alembic in offline (--sql) mode and applied as ONE
atomic batch through the configured Database (Neon HTTPS by default), so they work
on networks where Postgres port 5432 is blocked.

Constraint: statements are split on ";\\n". Avoid multi-statement function bodies
(e.g. plpgsql with inner semicolons at line ends) in migrations, or apply those by
hand in the Neon SQL Editor.
"""

import argparse
import asyncio
import io
import re
import sys
from pathlib import Path

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory

from app.db import DatabaseError, close_db, get_db

API_DIR = Path(__file__).resolve().parents[1]


def _alembic_cfg(buffer: io.StringIO | None = None) -> Config:
    cfg = Config(str(API_DIR / "alembic.ini"), output_buffer=buffer)
    cfg.set_main_option("script_location", str(API_DIR / "alembic"))
    return cfg


async def current_revision() -> str | None:
    try:
        return await get_db().fetch_val("select version_num from alembic_version")
    except DatabaseError as e:
        if e.code == "42P01":  # undefined_table: nothing applied yet
            return None
        raise


def split_sql(sql: str) -> list[str]:
    stmts = []
    for raw in sql.split(";\n"):
        s = re.sub(r"^\s*--.*$", "", raw, flags=re.MULTILINE).strip().rstrip(";").strip()
        if s and s.upper() not in ("BEGIN", "COMMIT"):
            stmts.append(s)
    return stmts


async def migrate(dry: bool) -> int:
    head = ScriptDirectory.from_config(_alembic_cfg()).get_current_head()
    cur = await current_revision()
    print(f"current: {cur or '(none)'}  head: {head}")
    if cur == head:
        print("up to date")
        return 0
    buf = io.StringIO()
    command.upgrade(_alembic_cfg(buf), f"{cur}:head" if cur else "head", sql=True)
    stmts = split_sql(buf.getvalue())
    if dry:
        print(";\n\n".join(stmts) + ";")
        return 0
    await get_db().transaction(stmts)
    print(f"applied {len(stmts)} statements; now at {await current_revision()}")
    return 0


async def _main(argv: list[str]) -> int:
    p = argparse.ArgumentParser(prog="app.cli")
    sub = p.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("migrate")
    m.add_argument("--dry", action="store_true")
    sub.add_parser("current")
    args = p.parse_args(argv)
    try:
        if args.cmd == "migrate":
            return await migrate(args.dry)
        print(await current_revision() or "(none)")
        return 0
    finally:
        await close_db()


if __name__ == "__main__":
    sys.exit(asyncio.run(_main(sys.argv[1:])))
