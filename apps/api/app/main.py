from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

import truststore
from fastapi import Depends, FastAPI
from fastapi.middleware.cors import CORSMiddleware

from app.config import get_settings
from app.db import Database, close_db, get_db
from app.routes import books, chat, learning, reading, reviews

# Use the OS trust store for every HTTPS client (OpenAI, Pinecone, R2), so TLS works
# behind proxies that inspect traffic.
truststore.inject_into_ssl()

settings = get_settings()


@asynccontextmanager
async def lifespan(_: FastAPI) -> AsyncIterator[None]:
    yield
    await close_db()


app = FastAPI(title="ReadPilot API", version="0.1.0", lifespan=lifespan)

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

DB = Annotated[Database, Depends(get_db)]

app.include_router(books.router)
app.include_router(chat.router)
app.include_router(reading.router)
app.include_router(learning.router)
app.include_router(reviews.router)


@app.get("/healthz")
async def healthz(db: DB) -> dict[str, str]:
    await db.fetch_val("select 1")
    return {"status": "ok", "db": settings.db_driver}
