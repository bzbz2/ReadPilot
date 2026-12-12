"""Ask/conversation routes with fake login, database and AI (no network)."""

import uuid
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app import clients, tutor
from app.auth import current_user
from app.db import compile_stmt, get_db
from app.main import app
from app.tutor import Passage

BOOK_ID = uuid.uuid4()
CONV_ID = uuid.uuid4()


def book(status: str = "ready", error: str | None = None) -> dict[str, Any]:
    return {
        "id": BOOK_ID,
        "title": "Stats",
        "author": None,
        "status": status,
        "error": error,
        "pages_count": 10,
        "created_at": datetime.now(UTC),
        "file_key": "k",
    }


class FakeDB:
    """fetch_one -> the book; fetch_val / fetch_all -> queued answers in call order."""

    def __init__(self, one: dict[str, Any] | None) -> None:
        self.one = one
        self.vals: list[Any] = []
        self.alls: list[list[dict[str, Any]]] = []
        self.sql: list[tuple[str, list[str | None]]] = []
        self.tx: list[tuple[str, list[str | None]]] = []

    async def fetch_one(self, stmt: Any) -> dict[str, Any] | None:
        self.sql.append(compile_stmt(stmt))
        return self.one

    async def fetch_val(self, stmt: Any) -> Any:
        self.sql.append(compile_stmt(stmt))
        return self.vals.pop(0) if self.vals else None

    async def fetch_all(self, stmt: Any) -> list[dict[str, Any]]:
        self.sql.append(compile_stmt(stmt))
        return self.alls.pop(0) if self.alls else []

    async def transaction(self, stmts: list[Any]) -> list[list[dict[str, Any]]]:
        self.tx = [compile_stmt(s) for s in stmts]
        return []


@pytest.fixture
def ai(monkeypatch: pytest.MonkeyPatch) -> dict[str, Any]:
    seen: dict[str, Any] = {"fail": False}

    async def fake_retrieve(user: str, book_id: uuid.UUID, q: str) -> list[Passage]:
        seen["retrieve"] = (user, book_id, q)
        if seen["fail"]:
            raise RuntimeError("pinecone down")
        return [Passage("Lift is measured with a holdout.", 2, 3)]

    async def fake_chat(messages: list[dict[str, str]]) -> tuple[str, int]:
        seen["messages"] = messages
        return "Use a holdout group [p. 2]. Not from [p. 8].", 42

    monkeypatch.setattr(tutor, "retrieve", fake_retrieve)
    monkeypatch.setattr(clients, "chat", fake_chat)
    return seen


@pytest.fixture
def db() -> Any:
    fake = FakeDB(book())
    app.dependency_overrides[get_db] = lambda: fake
    app.dependency_overrides[current_user] = lambda: "user_1"
    yield fake
    app.dependency_overrides.clear()


def ask(body: dict[str, Any]) -> Any:
    return TestClient(app).post(f"/books/{BOOK_ID}/ask", json=body)


def test_ask_requires_login() -> None:
    app.dependency_overrides[get_db] = lambda: FakeDB(book())
    try:
        resp = TestClient(app).post(f"/books/{BOOK_ID}/ask", json={"question": "hi"})
        assert resp.status_code in (401, 503)  # 503 when Clerk isn't configured
    finally:
        app.dependency_overrides.clear()


def test_ask_new_conversation_answers_and_saves(db: FakeDB, ai: dict[str, Any]) -> None:
    resp = ask({"question": "  How is lift measured?  "})
    assert resp.status_code == 200
    out = resp.json()
    assert out["answer"].startswith("Use a holdout group")
    assert out["citations"] == [2]  # page 8 was not in the context
    assert ai["retrieve"] == ("user_1", BOOK_ID, "How is lift measured?")

    sqls = [s for s, _ in db.tx]
    assert sqls[0].startswith("INSERT INTO conversations")
    assert sqls[1].startswith("INSERT INTO messages") and sqls[2].startswith("INSERT INTO messages")
    params = [p for _, ps in db.tx for p in ps]
    assert "user_1" in params and "How is lift measured?" in params
    assert out["conversation_id"] in params and out["message_id"] in params


def test_book_lookup_is_scoped_to_user(db: FakeDB, ai: dict[str, Any]) -> None:
    ask({"question": "q"})
    sql, params = db.sql[0]
    assert "books.user_id = $" in sql and "user_1" in params


def test_other_users_book_is_404(db: FakeDB, ai: dict[str, Any]) -> None:
    db.one = None
    assert ask({"question": "q"}).status_code == 404
    assert "retrieve" not in ai


@pytest.mark.parametrize(
    ("status", "error", "detail"),
    [
        ("processing", None, "Book is still processing"),
        ("uploading", None, "Book is still processing"),
        ("failed", "This PDF is password-protected.", "This PDF is password-protected."),
    ],
)
def test_book_not_ready_is_409(
    db: FakeDB, ai: dict[str, Any], status: str, error: str | None, detail: str
) -> None:
    db.one = book(status, error)
    resp = ask({"question": "q"})
    assert resp.status_code == 409 and resp.json()["detail"] == detail


@pytest.mark.parametrize(
    "body",
    [{"question": ""}, {"question": "   "}, {"question": "x" * 2001}, {"question": "q", "page": 0}],
)
def test_bad_input_is_422(db: FakeDB, ai: dict[str, Any], body: dict[str, Any]) -> None:
    assert ask(body).status_code == 422
    assert "retrieve" not in ai


def test_page_beyond_book_is_422(db: FakeDB, ai: dict[str, Any]) -> None:
    assert ask({"question": "q", "page": 11}).status_code == 422


def test_current_page_is_added_to_context(db: FakeDB, ai: dict[str, Any]) -> None:
    db.vals = ["Text of page 8"]
    resp = ask({"question": "I'm stuck", "page": 8})
    assert resp.status_code == 200
    assert "Text of page 8" in ai["messages"][-1]["content"]
    assert resp.json()["citations"] == [2, 8]  # page 8 is now in the context
    assert any("8" in [str(p) for p in ps] for s, ps in db.tx if "messages" in s)


def test_existing_conversation_sends_history(db: FakeDB, ai: dict[str, Any]) -> None:
    db.vals = [CONV_ID]  # conversation ownership check passes
    db.alls = [[{"role": "assistant", "content": "a1"}, {"role": "user", "content": "q1"}]]
    resp = ask({"question": "follow up", "conversation_id": str(CONV_ID)})
    assert resp.status_code == 200
    assert [m["content"] for m in ai["messages"][1:3]] == ["q1", "a1"]  # oldest first
    assert not any(s.startswith("INSERT INTO conversations") for s, _ in db.tx)
    conv_sql, conv_params = db.sql[1]
    assert "conversations.user_id = $" in conv_sql and "user_1" in conv_params
    assert "conversations.book_id = $" in conv_sql


def test_someone_elses_conversation_is_404(db: FakeDB, ai: dict[str, Any]) -> None:
    db.vals = [None]
    resp = ask({"question": "q", "conversation_id": str(uuid.uuid4())})
    assert resp.status_code == 404
    assert db.tx == []


def test_ai_failure_is_502_and_saves_nothing(db: FakeDB, ai: dict[str, Any]) -> None:
    ai["fail"] = True
    resp = ask({"question": "q"})
    assert resp.status_code == 502
    assert resp.json()["detail"] == "The tutor is unavailable, please try again"
    assert db.tx == []


def test_list_messages_scoped_and_ordered(db: FakeDB) -> None:
    now = datetime.now(UTC)
    db.vals = [CONV_ID]
    db.alls = [
        [
            {
                "id": uuid.uuid4(),
                "role": "user",
                "content": "q",
                "page_ref": None,
                "citations": None,
                "created_at": now,
            },
            {
                "id": uuid.uuid4(),
                "role": "assistant",
                "content": "a",
                "page_ref": None,
                "citations": [2],
                "created_at": now,
            },
        ]
    ]
    resp = TestClient(app).get(f"/books/{BOOK_ID}/conversations/{CONV_ID}/messages")
    assert resp.status_code == 200
    assert [m["role"] for m in resp.json()] == ["user", "assistant"]
    conv_sql, params = db.sql[1]
    assert "conversations.user_id = $" in conv_sql and "user_1" in params
    assert "ORDER BY messages.created_at" in db.sql[2][0]


def test_list_messages_other_users_conversation_is_404(db: FakeDB) -> None:
    db.vals = [None]
    resp = TestClient(app).get(f"/books/{BOOK_ID}/conversations/{CONV_ID}/messages")
    assert resp.status_code == 404
