"""Clients for outside services: OpenAI, Pinecone, Cloudflare R2.

Each is created on first use, so the app and tests start without any keys set.
Pinecone and R2 (boto3) have sync clients; their calls run in a worker thread.
"""

import asyncio
from functools import lru_cache
from typing import Any

import boto3
from botocore.config import Config
from openai import AsyncOpenAI
from pinecone import Pinecone

from app.config import get_settings

EMBED_BATCH = 100


@lru_cache
def openai_client() -> AsyncOpenAI:
    return AsyncOpenAI(api_key=get_settings().openai_api_key)


@lru_cache
def pinecone_index() -> Any:
    s = get_settings()
    return Pinecone(api_key=s.pinecone_api_key).Index(name=s.pinecone_index)


@lru_cache
def _r2() -> Any:
    s = get_settings()
    return boto3.client(
        "s3",
        endpoint_url=f"https://{s.r2_account_id}.r2.cloudflarestorage.com",
        aws_access_key_id=s.r2_access_key_id,
        aws_secret_access_key=s.r2_secret_access_key,
        region_name="auto",
        config=Config(signature_version="s3v4"),
    )


async def embed(texts: list[str]) -> list[list[float]]:
    model = get_settings().model_embed
    out: list[list[float]] = []
    for i in range(0, len(texts), EMBED_BATCH):
        resp = await openai_client().embeddings.create(
            model=model, input=texts[i : i + EMBED_BATCH]
        )
        out.extend(d.embedding for d in resp.data)
    return out


async def chat(messages: list[dict[str, str]], *, json: bool = False) -> tuple[str, int | None]:
    """One chat completion with MODEL_CHAT. Returns (text, total tokens).

    json=True asks the model for a single JSON object (the prompt must mention JSON).
    """
    model = get_settings().model_chat
    if not model:
        raise RuntimeError("MODEL_CHAT is not set")
    resp = await openai_client().chat.completions.create(
        model=model,
        messages=messages,  # type: ignore[arg-type]
        response_format={"type": "json_object"} if json else {"type": "text"},
    )
    tokens = resp.usage.total_tokens if resp.usage else None
    return resp.choices[0].message.content or "", tokens


async def r2_put(key: str, data: bytes, content_type: str) -> None:
    bucket = get_settings().r2_bucket
    await asyncio.to_thread(
        _r2().put_object, Bucket=bucket, Key=key, Body=data, ContentType=content_type
    )


async def r2_get(key: str) -> bytes:
    resp = await asyncio.to_thread(_r2().get_object, Bucket=get_settings().r2_bucket, Key=key)
    return await asyncio.to_thread(resp["Body"].read)


async def r2_delete(key: str) -> None:
    await asyncio.to_thread(_r2().delete_object, Bucket=get_settings().r2_bucket, Key=key)
