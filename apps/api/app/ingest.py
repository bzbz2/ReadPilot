"""Book processing: PDF -> page text in Neon -> chunks embedded into Pinecone.

Status goes uploading -> processing -> ready (or failed, with a message for the user).
Pinecone namespace = user id, so one user's search never sees another user's books.
"""

import asyncio
import io
import logging
import uuid
from dataclasses import dataclass
from typing import Any

from pypdf import PdfReader
from sqlalchemy import delete, func, insert, update

from app import clients
from app.db import Database
from app.models import Book, Chunk, Page

log = logging.getLogger(__name__)

CHUNK_CHARS = 3000  # ~750 tokens
OVERLAP_CHARS = 300
DB_BATCH = 100


class IngestError(Exception):
    """A problem with the book itself; the message is shown to the user."""


@dataclass
class ChunkData:
    text: str
    page_start: int
    page_end: int


def extract_pages(pdf: bytes) -> list[str]:
    try:
        reader = PdfReader(io.BytesIO(pdf))
        if reader.is_encrypted:
            raise IngestError("This PDF is password-protected.")
        # Postgres text can't hold NUL bytes
        return [(p.extract_text() or "").replace("\x00", "").strip() for p in reader.pages]
    except IngestError:
        raise
    except Exception as e:
        raise IngestError("This file could not be read as a PDF.") from e


def extract_toc(pdf: bytes) -> list[dict[str, Any]]:
    """Top-level chapters from the PDF outline as [{title, page}] (1-based), or [] if none.

    Outlines are often broken; any problem just means no chapters, never a failed book.
    """
    try:
        reader = PdfReader(io.BytesIO(pdf))
        toc: dict[int, str] = {}
        for item in reader.outline:
            if isinstance(item, list):  # nested sub-sections
                continue
            title = str(item.title or "").replace("\x00", "").strip()[:200]
            page = reader.get_destination_page_number(item) + 1
            if title and 1 <= page <= len(reader.pages) and page not in toc:
                toc[page] = title
        return [{"title": t, "page": p} for p, t in sorted(toc.items())]
    except Exception:
        log.warning("could not read the PDF outline", exc_info=True)
        return []


def chunk_pages(
    pages: list[str], max_chars: int = CHUNK_CHARS, overlap_chars: int = OVERLAP_CHARS
) -> list[ChunkData]:
    """Split page texts into overlapping chunks, remembering which pages each covers.

    The first word of each page carries a "[p.N]" marker, so the tutor can cite exact pages
    inside a chunk that spans several.
    """
    words = [
        (f"[p.{n}] {w}" if i == 0 else w, n)
        for n, text in enumerate(pages, start=1)
        for i, w in enumerate(text.split())
    ]
    chunks: list[ChunkData] = []
    start = 0
    while start < len(words):
        end, size = start, 0
        while end < len(words) and (end == start or size + len(words[end][0]) + 1 <= max_chars):
            size += len(words[end][0]) + 1
            end += 1
        piece = words[start:end]
        chunks.append(ChunkData(" ".join(w for w, _ in piece), piece[0][1], piece[-1][1]))
        if end >= len(words):
            break
        nxt, back = end, 0  # step back so neighbouring chunks share some text
        while nxt > start + 1 and back < overlap_chars:
            nxt -= 1
            back += len(words[nxt][0]) + 1
        start = nxt
    return chunks


def _batches(rows: list[dict[str, Any]]) -> list[list[dict[str, Any]]]:
    return [rows[i : i + DB_BATCH] for i in range(0, len(rows), DB_BATCH)]


async def process_book(db: Database, book_id: uuid.UUID, user_id: str, pdf: bytes) -> None:
    where = Book.id == book_id
    try:
        await db.execute(
            update(Book).where(where).values(status="processing", processing_started_at=func.now())
        )
        pages = await asyncio.to_thread(extract_pages, pdf)
        toc = await asyncio.to_thread(extract_toc, pdf)
        if not any(pages):
            raise IngestError("No text found in this PDF. Scanned books aren't supported yet.")
        chunks = chunk_pages(pages)

        page_rows = [
            {"book_id": book_id, "page_no": n, "text": t} for n, t in enumerate(pages, start=1)
        ]
        await db.transaction(
            [delete(Page).where(Page.book_id == book_id)]
            + [insert(Page).values(b) for b in _batches(page_rows)]
        )

        vectors = await clients.embed([c.text for c in chunks])
        ids = [f"{book_id}:{i}" for i in range(len(chunks))]
        await asyncio.to_thread(
            clients.pinecone_index().upsert,
            vectors=[
                {
                    "id": vid,
                    "values": vec,
                    "metadata": {
                        "book_id": str(book_id),
                        "page_start": c.page_start,
                        "page_end": c.page_end,
                        "text": c.text,
                    },
                }
                for vid, vec, c in zip(ids, vectors, chunks, strict=True)
            ],
            namespace=user_id,
            batch_size=100,
            show_progress=False,
        )

        chunk_rows = [
            {
                "book_id": book_id,
                "chunk_no": i,
                "pinecone_id": vid,
                "page_start": c.page_start,
                "page_end": c.page_end,
                "token_count": len(c.text) // 4,
            }
            for i, (vid, c) in enumerate(zip(ids, chunks, strict=True))
        ]
        await db.transaction(
            [delete(Chunk).where(Chunk.book_id == book_id)]
            + [insert(Chunk).values(b) for b in _batches(chunk_rows)]
            + [
                update(Book)
                .where(where)
                .values(status="ready", pages_count=len(pages), toc=toc, error=None)
            ]
        )
        log.info("book %s ready: %d pages, %d chunks", book_id, len(pages), len(chunks))
    except Exception as e:
        message = str(e) if isinstance(e, IngestError) else "Processing failed. Please try again."
        log.exception("book %s failed", book_id)
        await db.execute(update(Book).where(where).values(status="failed", error=message))
