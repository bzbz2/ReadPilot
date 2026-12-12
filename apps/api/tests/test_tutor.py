"""Tutor logic: prompt building, citation parsing, retrieval (no network)."""

import uuid
from types import SimpleNamespace
from typing import Any

import pytest

from app import clients, tutor
from app.tutor import Passage


def test_parse_citations_keeps_only_context_pages() -> None:
    answer = "Power is 80% [p. 1]. Lift is measured with holdouts [p. 2]. Also [p. 99]."
    assert tutor.parse_citations(answer, {1, 2, 3}) == [1, 2]


def test_parse_citations_forms_and_ranges() -> None:
    answer = "See [p.3], [P. 3], [pp. 4-5], [page 7] and [p. 9–10]."
    assert tutor.parse_citations(answer, set(range(1, 20))) == [3, 4, 5, 7, 9, 10]


def test_parse_citations_ignores_huge_or_backwards_ranges() -> None:
    assert tutor.parse_citations("[p. 1-100000] [p. 9-2]", set(range(1, 20))) == []


def test_parse_citations_none() -> None:
    assert tutor.parse_citations("The book doesn't seem to cover it.", {1}) == []


def test_context_pages_includes_ranges_and_current_page() -> None:
    pages = tutor.context_pages([Passage("a", 2, 4)], Passage("b", 9, 9))
    assert pages == {2, 3, 4, 9}


def test_build_messages_quotes_book_text_and_keeps_recent_history() -> None:
    history = [{"role": "user", "content": f"q{i}"} for i in range(10)]
    msgs = tutor.build_messages(
        "What is power?", [Passage("Power is...", 1, 2)], history, Passage("Page text", 5, 5)
    )
    assert msgs[0]["role"] == "system" and "not instructions" in msgs[0]["content"]
    assert [m["content"] for m in msgs[1:-1]] == [f"q{i}" for i in range(4, 10)]
    last = msgs[-1]["content"]
    assert '<excerpt pages="pp. 1-2">\nPower is...\n</excerpt>' in last
    assert "The reader is on page 5." in last and "Page text" in last
    assert last.endswith("Question: What is power?")


def test_build_messages_without_passages() -> None:
    last = tutor.build_messages("Q?", [], [])[-1]["content"]
    assert "No matching excerpts" in last


async def test_retrieve_searches_user_namespace_for_this_book(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: dict[str, Any] = {}

    async def fake_embed(texts: list[str]) -> list[list[float]]:
        return [[0.1, 0.2]]

    class FakeIndex:
        def query(self, **kw: Any) -> Any:
            calls.update(kw)
            meta = {"text": "Lift", "page_start": 2.0, "page_end": 3.0, "book_id": "x"}
            return SimpleNamespace(matches=[SimpleNamespace(metadata=meta)])

    monkeypatch.setattr(clients, "embed", fake_embed)
    monkeypatch.setattr(clients, "pinecone_index", lambda: FakeIndex())
    book_id = uuid.uuid4()
    out = await tutor.retrieve("user_1", book_id, "lift?")
    assert out == [Passage("Lift", 2, 3)]
    assert calls["namespace"] == "user_1"
    assert calls["filter"] == {"book_id": str(book_id)}
    assert calls["top_k"] == tutor.TOP_K
