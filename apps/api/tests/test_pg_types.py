import uuid
from datetime import UTC, date, datetime, time

import pytest
from sqlalchemy import Integer
from sqlalchemy.dialects.postgresql import ARRAY, JSONB

from app.pg_types import encode_param, parse_array, parse_value


@pytest.mark.parametrize(
    ("raw", "oid", "expected"),
    [
        ("t", 16, True),
        ("f", 16, False),
        ("42", 23, 42),
        ("9000000000", 20, 9000000000),
        ("2.5", 701, 2.5),
        ('{"a": [1, 2]}', 3802, {"a": [1, 2]}),
        ("2026-12-05", 1082, date(2026, 12, 5)),
        ("07:00:00", 1083, time(7, 0)),
        ("2026-12-05 16:20:56.871845+00", 1184, datetime(2026, 12, 5, 16, 20, 56, 871845, UTC)),
        ("hello", 25, "hello"),
        ("ready", 99999, "ready"),  # enum / unknown OID -> str
        (None, 23, None),
    ],
)
def test_parse_value(raw: str | None, oid: int, expected: object) -> None:
    assert parse_value(raw, oid) == expected


def test_parse_uuid() -> None:
    u = uuid.uuid4()
    assert parse_value(str(u), 2950) == u


def test_parse_arrays() -> None:
    assert parse_value("{1,2,NULL}", 1007) == [1, 2, None]
    assert parse_value("{}", 1007) == []
    assert parse_array('{"a b","c\\"d",plain}', str) == ["a b", 'c"d', "plain"]
    u = uuid.uuid4()
    assert parse_value(f"{{{u}}}", 2951) == [u]


def test_encode_params() -> None:
    assert encode_param(None) is None
    assert encode_param(True) == "true"
    assert encode_param([1, 2], ARRAY(Integer)) == "{1,2}"
    assert encode_param(["a b", 'q"', None]) == '{"a b","q\\"",NULL}'
    # JSONB lists must become JSON, not Postgres arrays
    assert encode_param([{"t": 1}], JSONB()) == '[{"t": 1}]'
    assert encode_param(datetime(2026, 1, 1, tzinfo=UTC)) == "2026-01-01T00:00:00+00:00"
