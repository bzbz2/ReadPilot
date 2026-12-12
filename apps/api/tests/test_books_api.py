"""Route tests with fake login, database and storage (no network)."""

import uuid
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app import clients
from app.auth import current_user
from app.db import compile_stmt, get_db
from app.main import app
from app.routes import books


class FakeDB:
    def __init__(self, one: dict[str, Any] | None = None) -> None:
        self.one = one
        self.sql: list[tuple[str, list[str | None]]] = []

    async def fetch_one(self, stmt: Any) -> dict[str, Any] | None:
        self.sql.append(compile_stmt(stmt))
        return self.one

    async def fetch_all(self, stmt: Any) -> list[dict[str, Any]]:
        self.sql.append(compile_stmt(stmt))
        return [self.one] if self.one else []


BOOK = {
    "id": uuid.uuid4(),
    "title": "Stats",
    "author": None,
    "status": "uploading",
    "error": None,
    "pages_count": None,
    "created_at": datetime.now(UTC),
}


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> Any:
    db = FakeDB(BOOK)
    uploads: list[str] = []

    async def fake_put(key: str, data: bytes, ct: str) -> None:
        uploads.append(key)

    async def no_processing(*_: Any) -> None:
        return None

    monkeypatch.setattr(clients, "r2_put", fake_put)
    monkeypatch.setattr(books, "process_book", no_processing)
    app.dependency_overrides[get_db] = lambda: db
    app.dependency_overrides[current_user] = lambda: "user_1"
    yield TestClient(app), db, uploads
    app.dependency_overrides.clear()


def test_requires_login() -> None:
    app.dependency_overrides[get_db] = lambda: FakeDB()
    try:
        resp = TestClient(app).get("/books")
        assert resp.status_code in (401, 503)  # 503 when Clerk isn't configured
    finally:
        app.dependency_overrides.clear()


def test_upload_pdf(client: Any) -> None:
    tc, db, uploads = client
    resp = tc.post("/books", files={"file": ("My Book.pdf", b"%PDF-1.7 ...", "application/pdf")})
    assert resp.status_code == 201
    assert resp.json()["title"] == "Stats"
    assert uploads[0].startswith("books/user_1/")
    sql, params = db.sql[0]
    assert sql.startswith("INSERT INTO books") and "My Book" in params


def test_rejects_non_pdf(client: Any) -> None:
    tc, _, uploads = client
    resp = tc.post("/books", files={"file": ("x.pdf", b"not a pdf", "application/pdf")})
    assert resp.status_code == 415
    assert uploads == []


def test_book_lookup_is_scoped_to_user(client: Any) -> None:
    tc, db, _ = client
    assert tc.get(f"/books/{BOOK['id']}").status_code == 200
    sql, params = db.sql[0]
    assert "books.user_id = $" in sql and "user_1" in params


def test_other_users_book_is_404(client: Any) -> None:
    tc, db, _ = client
    db.one = None
    assert tc.get(f"/books/{uuid.uuid4()}").status_code == 404
