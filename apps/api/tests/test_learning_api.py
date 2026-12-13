"""Chapter, summary and quiz routes with fake login, database and AI (no network)."""

import json
import uuid
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app import clients
from app.auth import current_user
from app.db import compile_stmt, get_db
from app.main import app

BOOK_ID = uuid.uuid4()
URL = f"/books/{BOOK_ID}"
PAGES = [{"page_no": 2, "text": "Power is..."}, {"page_no": 3, "text": "Lift is..."}]


def book(status: str = "ready") -> dict[str, Any]:
    return {
        "id": BOOK_ID,
        "title": "Stats",
        "author": None,
        "status": status,
        "error": None,
        "pages_count": 100,
        "created_at": datetime.now(UTC),
        "file_key": "k",
    }


class FakeDB:
    def __init__(self) -> None:
        self.one: Any = book()
        self.val: Any = None
        self.rows: list[dict[str, Any]] = PAGES
        self.sql: list[tuple[str, list[str | None]]] = []

    async def fetch_one(self, stmt: Any) -> Any:
        self.sql.append(compile_stmt(stmt))
        return self.one

    async def fetch_val(self, stmt: Any) -> Any:
        self.sql.append(compile_stmt(stmt))
        return self.val

    async def fetch_all(self, stmt: Any) -> list[dict[str, Any]]:
        self.sql.append(compile_stmt(stmt))
        return self.rows


@pytest.fixture
def db() -> Any:
    fake = FakeDB()
    app.dependency_overrides[get_db] = lambda: fake
    app.dependency_overrides[current_user] = lambda: "user_1"
    yield fake
    app.dependency_overrides.clear()


@pytest.fixture
def ai(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    seen: dict[str, Any] = {"reply": "- Power matters [p. 2]. Not [p. 40].", "fail": False}

    async def fake_chat(messages: list[dict[str, str]], *, json: bool = False) -> tuple[str, int]:
        seen["messages"], seen["json"] = messages, json
        if seen["fail"]:
            raise RuntimeError("openai down")
        return seen["reply"], 10

    monkeypatch.setattr(clients, "chat", fake_chat)
    return seen


tc = TestClient(app)


def test_requires_login() -> None:
    app.dependency_overrides[get_db] = lambda: FakeDB()
    try:
        r = tc.post(f"{URL}/summary", json={"page_start": 1, "page_end": 2})
        assert r.status_code in (401, 503)
    finally:
        app.dependency_overrides.clear()


def test_chapters(db: FakeDB) -> None:
    db.val = [{"title": "Intro", "page": 1}, {"title": "Lift", "page": 50}]
    r = tc.get(f"{URL}/chapters")
    assert r.status_code == 200
    assert r.json() == [
        {"title": "Intro", "page_start": 1, "page_end": 49},
        {"title": "Lift", "page_start": 50, "page_end": 100},
    ]
    sql, params = db.sql[1]
    assert "books.user_id = $" in sql and "user_1" in params


def test_summary_uses_range_text_and_filters_citations(db: FakeDB, ai: dict[str, Any]) -> None:
    r = tc.post(f"{URL}/summary", json={"page_start": 2, "page_end": 3})
    assert r.status_code == 200
    assert r.json()["citations"] == [2]  # p. 40 is outside the range
    assert "[p.2] Power is...\n[p.3] Lift is..." in ai["messages"][1]["content"]
    assert ai["json"] is False
    pages_sql, params = db.sql[1]
    assert "pages.page_no >= $" in pages_sql and "pages.page_no <= $" in pages_sql
    assert "2" in params and "3" in params


def test_quiz_returns_validated_questions(db: FakeDB, ai: dict[str, Any]) -> None:
    q = {
        "question": "Q?",
        "options": ["a", "b", "c", "d"],
        "answer_index": 2,
        "explanation": "E",
        "page": 3,
    }
    ai["reply"] = json.dumps({"questions": [q, {**q, "page": 77}]})
    r = tc.post(f"{URL}/quiz", json={"page_start": 2, "page_end": 3, "count": 2})
    assert r.status_code == 200
    qs = r.json()["questions"]
    assert [x["page"] for x in qs] == [3, None] and qs[0]["answer_index"] == 2
    assert ai["json"] is True and "exactly 2 questions" in ai["messages"][0]["content"]


def test_bad_quiz_json_is_502(db: FakeDB, ai: dict[str, Any]) -> None:
    ai["reply"] = "sorry, no quiz"
    assert tc.post(f"{URL}/quiz", json={"page_start": 2, "page_end": 3}).status_code == 502


def test_ai_failure_is_502(db: FakeDB, ai: dict[str, Any]) -> None:
    ai["fail"] = True
    r = tc.post(f"{URL}/summary", json={"page_start": 2, "page_end": 3})
    assert (
        r.status_code == 502 and r.json()["detail"] == "The tutor is unavailable, please try again"
    )


@pytest.mark.parametrize(
    "body",
    [
        {"page_start": 0, "page_end": 2},
        {"page_start": 5, "page_end": 4},
        {"page_start": 1, "page_end": 51},
        {"page_start": 90, "page_end": 101},
        {"page_start": 1, "page_end": 2, "count": 11},
    ],
)
def test_bad_range_is_422(db: FakeDB, ai: dict[str, Any], body: dict[str, Any]) -> None:
    assert tc.post(f"{URL}/quiz", json=body).status_code == 422
    assert "messages" not in ai


def test_blank_pages_are_422(db: FakeDB, ai: dict[str, Any]) -> None:
    db.rows = [{"page_no": 2, "text": "  "}]
    r = tc.post(f"{URL}/summary", json={"page_start": 2, "page_end": 2})
    assert r.status_code == 422 and r.json()["detail"] == "These pages have no text"


def test_not_ready_is_409(db: FakeDB, ai: dict[str, Any]) -> None:
    db.one = book("processing")
    assert tc.post(f"{URL}/summary", json={"page_start": 1, "page_end": 2}).status_code == 409


def test_other_users_book_is_404(db: FakeDB, ai: dict[str, Any]) -> None:
    db.one = None
    assert tc.post(f"{URL}/quiz", json={"page_start": 1, "page_end": 2}).status_code == 404
    assert tc.get(f"{URL}/chapters").status_code == 404
