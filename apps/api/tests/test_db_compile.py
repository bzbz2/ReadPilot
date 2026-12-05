import uuid

from sqlalchemy import insert, select

from app.cli import split_sql
from app.db import compile_stmt
from app.models import Book, Message


def test_compile_in_and_limit_positions() -> None:
    ids = [uuid.uuid4(), uuid.uuid4()]
    sql, params = compile_stmt(
        select(Book.id).where(Book.user_id == "u1", Book.id.in_(ids)).limit(5)
    )
    # $n numbering must line up with params list order
    assert "$1" in sql and "$4" in sql
    assert params[0] == "u1"
    assert set(params[1:]) == {"5", str(ids[0]), str(ids[1])}
    assert params[sql_index(sql, "LIMIT")] == "5"


def sql_index(sql: str, keyword: str) -> int:
    after = sql.split(keyword, 1)[1]
    n = int(after.split("$", 1)[1].split(":", 1)[0])
    return n - 1


def test_compile_array_and_jsonb() -> None:
    _, params = compile_stmt(
        insert(Message).values(
            conversation_id=uuid.uuid4(), role="user", content="x", citations=[3, 4]
        )
    )
    assert "{3,4}" in params
    _, params = compile_stmt(
        insert(Book).values(user_id="u", title="t", file_key="k", toc=[{"p": 1}])
    )
    assert '[{"p": 1}]' in params


def test_split_sql() -> None:
    sql = (
        "BEGIN;\n\n-- Running upgrade\n\nCREATE TABLE a (x int);\n\n"
        "INSERT INTO a VALUES (1);\n\nCOMMIT;\n"
    )
    assert split_sql(sql) == ["CREATE TABLE a (x int)", "INSERT INTO a VALUES (1)"]
