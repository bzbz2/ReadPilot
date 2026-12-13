"""Reading progress and bookmark routes with fake login and database (no network)."""

import uuid
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.auth import current_user
from app.db import compile_stmt, get_db
from app.main import app

BOOK_ID = uuid.uuid4()
NOW = datetime.now(UTC)


def book(status: str = "ready") -> dict[str, Any]:
    return {
        "id": BOOK_ID,
        "title": "Stats",
        "author": None,
        "status": status,
        "error": None,
        "pages_count": 200,
        "created_at": NOW,
        "file_key": "k",
    }


class FakeDB:
    """fetch_one answers come from a queue (the book lookup is always first)."""

    def __init__(self) -> None:
        self.ones: list[Any] = [book()]
        self.alls: list[list[dict[str, Any]]] = []
        self.rowcount = 1
        self.sql: list[tuple[str, list[str | None]]] = []

    async def fetch_one(self, stmt: Any) -> Any:
        self.sql.append(compile_stmt(stmt))
        return self.ones.pop(0) if self.ones else None

    async def fetch_all(self, stmt: Any) -> list[dict[str, Any]]:
        self.sql.append(compile_stmt(stmt))
        return self.alls.pop(0) if self.alls else []

    async def execute(self, stmt: Any) -> int:
        self.sql.append(compile_stmt(stmt))
        return self.rowcount

    async def transaction(self, stmts: list[Any]) -> list[list[Any]]:
        out = []
        for s in stmts:
            self.sql.append(compile_stmt(s))
            out.append([self.ones.pop(0)] if self.ones else [])
        return out


@pytest.fixture
def db() -> Any:
    fake = FakeDB()
    app.dependency_overrides[get_db] = lambda: fake
    app.dependency_overrides[current_user] = lambda: "user_1"
    yield fake
    app.dependency_overrides.clear()


tc = TestClient(app)
URL = f"/books/{BOOK_ID}"


def test_requires_login() -> None:
    app.dependency_overrides[get_db] = lambda: FakeDB()
    try:
        assert tc.get("/reading").status_code in (401, 503)
        assert tc.put(f"{URL}/progress", json={"last_page": 2}).status_code in (401, 503)
    finally:
        app.dependency_overrides.clear()


def test_progress_defaults_to_page_one(db: FakeDB) -> None:
    resp = tc.get(f"{URL}/progress")
    assert resp.status_code == 200
    assert resp.json() == {"last_page": 1, "percent": 0.0, "updated_at": None}


def test_save_progress_upserts_with_computed_percent(db: FakeDB) -> None:
    db.ones.append({"last_page": 50, "percent": 25.0, "updated_at": NOW})
    resp = tc.put(f"{URL}/progress", json={"last_page": 50, "device": "phone"})
    assert resp.status_code == 200 and resp.json()["percent"] == 25.0
    sql, params = db.sql[1]
    assert sql.startswith("INSERT INTO reading_progress") and "ON CONFLICT" in sql
    assert "user_1" in params and "25.0" in params
    assert db.sql[2][0].startswith("INSERT INTO activity_days")  # counts toward the streak


@pytest.mark.parametrize("page", [0, 201])
def test_progress_page_out_of_range(db: FakeDB, page: int) -> None:
    assert tc.put(f"{URL}/progress", json={"last_page": page}).status_code == 422


def test_progress_on_unready_book_is_409(db: FakeDB) -> None:
    db.ones = [book("processing")]
    assert tc.put(f"{URL}/progress", json={"last_page": 1}).status_code == 409


def test_other_users_book_is_404(db: FakeDB) -> None:
    db.ones = [None]
    assert tc.get(f"{URL}/progress").status_code == 404
    db.ones = [None]
    assert tc.get(f"{URL}/bookmarks").status_code == 404
    sql, params = db.sql[0]
    assert "books.user_id = $" in sql and "user_1" in params


def test_recent_reading_scoped_and_newest_first(db: FakeDB) -> None:
    db.alls = [[{"book_id": BOOK_ID, "last_page": 3, "percent": 1.5, "updated_at": NOW}]]
    resp = tc.get("/reading")
    assert resp.status_code == 200 and resp.json()[0]["last_page"] == 3
    sql, params = db.sql[0]
    assert "reading_progress.user_id = $" in sql and "user_1" in params
    assert "ORDER BY reading_progress.updated_at DESC" in sql


def test_add_and_list_bookmarks(db: FakeDB) -> None:
    db.ones.append({"id": uuid.uuid4(), "page_no": 7, "label": "formula", "created_at": NOW})
    resp = tc.post(f"{URL}/bookmarks", json={"page_no": 7, "label": "  formula "})
    assert resp.status_code == 201 and resp.json()["label"] == "formula"
    sql, params = db.sql[1]
    assert sql.startswith("INSERT INTO bookmarks") and "formula" in params and "user_1" in params

    db.ones = [book()]
    db.alls = [[{"id": uuid.uuid4(), "page_no": 7, "label": None, "created_at": NOW}]]
    assert [b["page_no"] for b in tc.get(f"{URL}/bookmarks").json()] == [7]
    assert "bookmarks.user_id = $" in db.sql[-1][0]


@pytest.mark.parametrize(
    "body", [{"page_no": 0}, {"page_no": 201}, {"page_no": 1, "label": "x" * 101}]
)
def test_bad_bookmark_is_422(db: FakeDB, body: dict[str, Any]) -> None:
    assert tc.post(f"{URL}/bookmarks", json=body).status_code == 422


def test_delete_bookmark_scoped(db: FakeDB) -> None:
    assert tc.delete(f"{URL}/bookmarks/{uuid.uuid4()}").status_code == 204
    sql, params = db.sql[0]
    assert "bookmarks.user_id = $" in sql and "user_1" in params


def test_delete_someone_elses_bookmark_is_404(db: FakeDB) -> None:
    db.rowcount = 0
    assert tc.delete(f"{URL}/bookmarks/{uuid.uuid4()}").status_code == 404
