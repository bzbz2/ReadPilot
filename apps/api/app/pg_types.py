"""Text-format Postgres value parsing/encoding for the Neon HTTPS driver.

The Neon SQL endpoint (with `Neon-Raw-Text-Output: true`) returns every value as
its Postgres text representation plus the column type OID. We parse by OID here.
"""

import json
import uuid
from collections.abc import Callable
from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from sqlalchemy import ARRAY, JSON
from sqlalchemy.types import TypeEngine


def _parse_bool(v: str) -> bool:
    return v == "t"


def _parse_timestamp(v: str) -> datetime:
    # Postgres: "2026-12-05 10:11:12.123456+00" — fromisoformat (3.11+) accepts this
    if v in ("infinity", "-infinity"):
        return datetime.max if v == "infinity" else datetime.min
    return datetime.fromisoformat(v)


def parse_array(v: str, elem: Callable[[str], Any]) -> list[Any]:
    """Parse a 1-D Postgres array literal like {1,2,NULL} or {"a b","c\\"d"}."""
    if not (v.startswith("{") and v.endswith("}")):
        raise ValueError(f"not a postgres array literal: {v!r}")
    body = v[1:-1]
    out: list[Any] = []
    if body == "":
        return out
    i, n = 0, len(body)
    while i < n:
        if body[i] == '"':
            i += 1
            buf: list[str] = []
            while body[i] != '"':
                if body[i] == "\\":
                    i += 1
                buf.append(body[i])
                i += 1
            i += 1  # closing quote
            out.append(elem("".join(buf)))
        else:
            j = body.find(",", i)
            j = n if j == -1 else j
            raw = body[i:j]
            out.append(None if raw == "NULL" else elem(raw))
            i = j
        if i < n and body[i] == ",":
            i += 1
    return out


_SCALAR: dict[int, Callable[[str], Any]] = {
    16: _parse_bool,
    20: int,
    21: int,
    23: int,
    26: int,
    114: json.loads,
    700: float,
    701: float,
    1082: date.fromisoformat,
    1083: time.fromisoformat,
    1114: _parse_timestamp,
    1184: _parse_timestamp,
    1700: Decimal,
    2950: uuid.UUID,
    3802: json.loads,
}

# array OID -> element OID
_ARRAY_ELEM: dict[int, int] = {
    1000: 16,
    1005: 21,
    1007: 23,
    1016: 20,
    1009: 25,
    1015: 1043,
    1021: 700,
    1022: 701,
    1182: 1082,
    1185: 1184,
    2951: 2950,
    3807: 3802,
}


def parse_value(v: str | None, oid: int) -> Any:
    if v is None:
        return None
    if oid in _ARRAY_ELEM:
        elem = _SCALAR.get(_ARRAY_ELEM[oid], str)
        return parse_array(v, elem)
    return _SCALAR.get(oid, str)(v)  # text/varchar/enums/unknown -> str


def _quote_array_elem(x: Any) -> str:
    if x is None:
        return "NULL"
    s = encode_scalar(x)
    if s == "" or any(c in s for c in ',{}"\\ ') or s.upper() == "NULL":
        s = '"' + s.replace("\\", "\\\\").replace('"', '\\"') + '"'
    return s


def encode_scalar(v: Any) -> str:
    if isinstance(v, bool):
        return "true" if v else "false"
    if isinstance(v, datetime | date | time):
        return v.isoformat()
    if isinstance(v, uuid.UUID | Decimal | int | float):
        return str(v)
    if isinstance(v, dict):
        return json.dumps(v)
    return str(v)


def encode_param(v: Any, type_: TypeEngine[Any] | None = None) -> str | None:
    """Encode a Python value to Postgres text input format."""
    if v is None:
        return None
    if type_ is not None and isinstance(type_, JSON):
        return json.dumps(v)
    if isinstance(v, list | tuple) and (type_ is None or isinstance(type_, ARRAY)):
        return "{" + ",".join(_quote_array_elem(x) for x in v) + "}"
    return encode_scalar(v)
