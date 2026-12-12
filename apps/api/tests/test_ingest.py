import pytest

from app.ingest import IngestError, chunk_pages, extract_pages


def test_chunks_cover_all_text_and_track_pages() -> None:
    pages = [" ".join(f"p{n}w{i}" for i in range(300)) for n in range(1, 4)]
    chunks = chunk_pages(pages, max_chars=1000, overlap_chars=100)
    assert len(chunks) > 3
    assert chunks[0].page_start == 1 and chunks[-1].page_end == 3
    assert all(len(c.text) <= 1000 for c in chunks)
    joined = " ".join(c.text for c in chunks)
    assert all(f"p{n}w299" in joined for n in (1, 2, 3))


def test_chunks_overlap() -> None:
    chunks = chunk_pages([" ".join(f"w{i}" for i in range(500))], 500, 50)
    assert chunks[0].text.split()[-1] in chunks[1].text.split()[:20]


def test_empty_pages_give_no_chunks() -> None:
    assert chunk_pages(["", "  "]) == []


def test_long_word_does_not_loop_forever() -> None:
    assert len(chunk_pages(["x" * 5000 + " y"], 1000, 100)) == 2


def test_not_a_pdf_raises_user_message() -> None:
    with pytest.raises(IngestError, match="could not be read"):
        extract_pages(b"%PDF-1.4 garbage")


def test_each_page_start_is_marked() -> None:
    chunks = chunk_pages(["alpha beta", "", "gamma delta"])
    assert chunks[0].text == "[p.1] alpha beta [p.3] gamma delta"
    assert (chunks[0].page_start, chunks[0].page_end) == (1, 3)
