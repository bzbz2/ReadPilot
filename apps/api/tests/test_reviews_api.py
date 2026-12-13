"""Review and stats routes with fake login and database (no network)."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.auth import current_user
from app.db import compile_stmt, get_db
from app.main import app

BOOK_ID = uuid.uuid4()
ITEM_ID = uuid.uuid4()
NOW = datetime.now(UTC)


def book(status: str = "ready") -> dict[str, Any]:
    return {
        "id": BOOK_ID,
        "title": "Stats",
        "author": None,
        "status": status,
        "error": None,
        "pages_count": 20,
        "created_at": NOW,
        "file_key": "k",
    }


class FakeDB:
    """fetch_one answers come from `ones`; each transaction() call takes one entry of `txs`."""

    def __init__(self) -> None:
        self.ones: list[Any] = []
        self.txs: list[list[list[dict[str, Any]]]] = []
        self.sql: list[tuple[str, list[str | None]]] = []

    async def fetch_one(self, stmt: Any) -> Any:
        self.sql.append(compile_stmt(stmt))
        return self.ones.pop(0) if self.ones else None

    async def transaction(self, stmts: list[Any]) -> list[list[dict[str, Any]]]:
        self.sql.extend(compile_stmt(s) for s in stmts)
        return self.txs.pop(0) if self.txs else [[] for _ in stmts]


@pytest.fixture
def db() -> Any:
    fake = FakeDB()
    app.dependency_overrides[get_db] = lambda: fake
    app.dependency_overrides[current_user] = lambda: "user_1"
    yield fake
    app.dependency_overrides.clear()


tc = TestClient(app)
QUESTION = {
    "question": "What is power?",
    "options": ["A", "B", "C", "D"],
    "answer_index": 2,
    "explanation": "Because C.",
    "page": 5,
    "chapter": "Ch 1",
}


def test_requires_login() -> None:
    app.dependency_overrides[get_db] = lambda: FakeDB()
    try:
        assert tc.get("/reviews/due").status_code in (401, 503)
        assert tc.get("/stats").status_code in (401, 503)
        url = f"/reviews/{ITEM_ID}/answer"
        assert tc.post(url, json={"choice": 0}).status_code in (401, 503)
    finally:
        app.dependency_overrides.clear()


def test_save_wrong_answer_for_review(db: FakeDB) -> None:
    db.ones = [book(), None]  # book lookup, no existing item
    due = NOW + timedelta(days=1)
    db.txs = [[[{"id": ITEM_ID, "next_review_at": due}], []]]
    resp = tc.post(f"/books/{BOOK_ID}/review-items", json=QUESTION)
    assert resp.status_code == 201 and resp.json()["id"] == str(ITEM_ID)
    insert_sql, params = db.sql[2]
    assert insert_sql.startswith("INSERT INTO quiz_items")
    assert "user_1" in params and "C" in params and "5" in params  # right option text, page
    assert db.sql[3][0].startswith("INSERT INTO activity_days")


def test_same_question_again_restarts_instead_of_duplicate(db: FakeDB) -> None:
    db.ones = [book(), {"id": ITEM_ID}]
    db.txs = [[[{"id": ITEM_ID, "next_review_at": NOW}], []]]
    assert tc.post(f"/books/{BOOK_ID}/review-items", json=QUESTION).status_code == 201
    sql, params = db.sql[2]
    assert sql.startswith("UPDATE quiz_items") and "user_1" in params


def test_page_out_of_range_saved_without_page(db: FakeDB) -> None:
    db.ones = [book(), None]
    db.txs = [[[{"id": ITEM_ID, "next_review_at": NOW}], []]]
    tc.post(f"/books/{BOOK_ID}/review-items", json={**QUESTION, "page": 99})
    assert "99" not in db.sql[2][1]


@pytest.mark.parametrize(
    "bad",
    [
        {"options": ["A", "B", "C"]},
        {"answer_index": 4},
        {"question": "   "},
        {"options": ["A", "B", "C", ""]},
    ],
)
def test_save_validates(db: FakeDB, bad: dict[str, Any]) -> None:
    db.ones = [book()]
    resp = tc.post(f"/books/{BOOK_ID}/review-items", json={**QUESTION, **bad})
    assert resp.status_code == 422


def test_save_other_users_book_404_and_unready_409(db: FakeDB) -> None:
    db.ones = [None]
    assert tc.post(f"/books/{BOOK_ID}/review-items", json=QUESTION).status_code == 404
    db.ones = [book("processing")]
    assert tc.post(f"/books/{BOOK_ID}/review-items", json=QUESTION).status_code == 409


def test_due_list_is_scoped_and_hides_answer(db: FakeDB) -> None:
    item = {
        "id": ITEM_ID,
        "book_id": BOOK_ID,
        "book_title": "Stats",
        "chapter": None,
        "question": "Q?",
        "options": ["A", "B", "C", "D"],
        "page": 3,
        "step": 1,
    }
    db.txs = [[[{"count_1": 1}], [item]]]
    resp = tc.get("/reviews/due")
    assert resp.status_code == 200
    body = resp.json()
    assert body["due_count"] == 1 and "answer_index" not in body["items"][0]
    for sql, params in db.sql:
        assert "quiz_items.user_id = $1" in sql and params[0] == "user_1"


def _item(step: int = 0, due: datetime | None = NOW - timedelta(minutes=1)) -> dict[str, Any]:
    return {
        "id": ITEM_ID,
        "answer_index": 2,
        "explanation": "Because C.",
        "page": 5,
        "step": step,
        "next_review_at": due,
    }


def test_right_answer_moves_to_next_interval(db: FakeDB) -> None:
    db.ones = [_item(step=0)]
    resp = tc.post(f"/reviews/{ITEM_ID}/answer", json={"choice": 2})
    body = resp.json()
    assert resp.status_code == 200 and body["correct"] and body["step"] == 1
    assert not body["mastered"]
    next_at = datetime.fromisoformat(body["next_review_at"])
    assert timedelta(days=2.9) < next_at - NOW < timedelta(days=3.1)
    assert db.sql[1][0].startswith("UPDATE quiz_items") and "user_1" in db.sql[1][1]
    assert db.sql[2][0].startswith("INSERT INTO activity_days")


def test_wrong_answer_starts_over(db: FakeDB) -> None:
    db.ones = [_item(step=2)]
    body = tc.post(f"/reviews/{ITEM_ID}/answer", json={"choice": 0}).json()
    assert body["correct"] is False and body["step"] == 0 and body["answer_index"] == 2


def test_right_at_last_step_is_mastered(db: FakeDB) -> None:
    db.ones = [_item(step=2)]
    body = tc.post(f"/reviews/{ITEM_ID}/answer", json={"choice": 2}).json()
    assert body["mastered"] and body["next_review_at"] is None


def test_answer_not_yours_404_not_due_409(db: FakeDB) -> None:
    db.ones = [None]
    assert tc.post(f"/reviews/{ITEM_ID}/answer", json={"choice": 1}).status_code == 404
    db.ones = [_item(due=NOW + timedelta(days=2))]
    assert tc.post(f"/reviews/{ITEM_ID}/answer", json={"choice": 1}).status_code == 409
    db.ones = [_item(step=3, due=None)]
    assert tc.post(f"/reviews/{ITEM_ID}/answer", json={"choice": 1}).status_code == 409
    assert tc.post(f"/reviews/{ITEM_ID}/answer", json={"choice": 9}).status_code == 422


def test_stats(db: FakeDB) -> None:
    today = datetime.now(UTC).date()
    days = [{"day": today - timedelta(days=n)} for n in (0, 1, 2, 5)]
    db.txs = [
        [
            [{"count_1": 2}],
            [{"avg": 37.456}],
            [{"due": 1, "learning": 3, "mastered": 4}],
            days,
        ]
    ]
    body = tc.get("/stats").json()
    assert body == {
        "books": 2,
        "avg_percent": 37.5,
        "streak_days": 3,
        "active_today": True,
        "due": 1,
        "learning": 3,
        "mastered": 4,
    }
    assert all("user_1" in params for _, params in db.sql)


def test_stats_empty(db: FakeDB) -> None:
    db.txs = [[[{"count_1": 0}], [{"avg": 0}], [{"due": 0, "learning": 0, "mastered": 0}], []]]
    body = tc.get("/stats").json()
    assert body["streak_days"] == 0 and body["active_today"] is False
