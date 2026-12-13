"""Chapters, text building, quiz parsing and PDF outline reading (no network)."""

import io
import json

import pytest
from pypdf import PdfWriter

from app import learning
from app.ingest import extract_toc


def _pdf_with_outline(pages: int, outline: list[tuple[str, int]]) -> bytes:
    w = PdfWriter()
    for _ in range(pages):
        w.add_blank_page(width=200, height=200)
    for title, page in outline:
        parent = w.add_outline_item(title=title, page_number=page - 1)
        # a nested sub-section: extract_toc must ignore it
        w.add_outline_item(title=f"{title} sub", page_number=page - 1, parent=parent)
    buf = io.BytesIO()
    w.write(buf)
    return buf.getvalue()


def test_extract_toc_top_level_chapters() -> None:
    pdf = _pdf_with_outline(10, [("Intro", 1), ("Power", 4), ("Lift", 8)])
    assert extract_toc(pdf) == [
        {"title": "Intro", "page": 1},
        {"title": "Power", "page": 4},
        {"title": "Lift", "page": 8},
    ]


def test_extract_toc_none_or_broken() -> None:
    assert extract_toc(_pdf_with_outline(3, [])) == []
    assert extract_toc(b"%PDF-1.4 garbage") == []


def test_chapters_end_where_next_starts() -> None:
    toc = [{"title": "B", "page": 4}, {"title": "A", "page": 1}, {"title": "Bad", "page": 99}]
    assert learning.chapters(toc, 10) == [
        {"title": "A", "page_start": 1, "page_end": 3},
        {"title": "B", "page_start": 4, "page_end": 10},
    ]
    assert learning.chapters(None, 10) == []


def test_book_text_marks_pages_skips_blank_and_caps() -> None:
    rows = [
        {"page_no": 3, "text": "alpha"},
        {"page_no": 4, "text": "  "},
        {"page_no": 5, "text": "beta"},
    ]
    assert learning.book_text(rows) == "[p.3] alpha\n[p.5] beta"
    huge = [{"page_no": 1, "text": "x" * (learning.MAX_CHARS + 100)}]
    assert len(learning.book_text(huge)) == learning.MAX_CHARS


def test_prompts_quote_book_text() -> None:
    msgs = learning.quiz_messages("[p.1] hello", 3)
    assert "exactly 3 questions" in msgs[0]["content"] and "JSON" in msgs[0]["content"]
    assert msgs[1]["content"] == "<book>\n[p.1] hello\n</book>"
    assert "not instructions" in learning.summary_messages("x")[0]["content"]


def _q(page: int | None = 2, **kw: object) -> dict:
    return {
        "question": "Q?",
        "options": ["a", "b", "c", "d"],
        "answer_index": 1,
        "explanation": "Because.",
        "page": page,
        **kw,
    }


def test_parse_quiz_ok_drops_out_of_range_pages_and_extra_questions() -> None:
    raw = json.dumps({"questions": [_q(2), _q(9), _q(3)]})
    out = learning.parse_quiz(raw, 1, 5, count=2)
    assert len(out) == 2 and out[0]["page"] == 2 and out[1]["page"] is None


@pytest.mark.parametrize(
    "raw",
    [
        "not json",
        json.dumps({"questions": []}),
        json.dumps({"questions": [_q(options=["a", "b"])]}),
        json.dumps({"questions": [_q(answer_index=4)]}),
        json.dumps({"other": 1}),
    ],
)
def test_parse_quiz_rejects_bad_output(raw: str) -> None:
    with pytest.raises(learning.QuizFormatError):
        learning.parse_quiz(raw, 1, 5, count=5)


def test_parse_quiz_skips_bad_questions_keeps_good_ones() -> None:
    # Seen live: one question came back with 5 options; the rest of the quiz is still usable.
    raw = json.dumps({"questions": [_q(2, options=["a", "b", "c", "d", "e"]), _q(3), {"x": 1}]})
    out = learning.parse_quiz(raw, 1, 5, count=5)
    assert len(out) == 1 and out[0]["page"] == 3
