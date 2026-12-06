import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

import models
from config import settings


async def test_create_link_returns_201_and_a_code(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    response = await client.post(
        "/api/links", json={"target_url": "https://example.com/some/page"}
    )

    assert response.status_code == 201
    body = response.json()
    assert body["target_url"] == "https://example.com/some/page"
    assert len(body["code"]) == 7
    assert body["short_url"] == f"{settings.base_url.rstrip('/')}/{body['code']}"
    assert body["created_at"]

    link = await db_session.scalar(
        select(models.Link).where(models.Link.code == body["code"])
    )
    assert link is not None
    assert link.target_url == "https://example.com/some/page"


async def test_same_url_twice_creates_two_links(client: httpx.AsyncClient) -> None:
    payload = {"target_url": "https://example.com/"}

    first = await client.post("/api/links", json=payload)
    second = await client.post("/api/links", json=payload)

    assert first.status_code == second.status_code == 201
    assert first.json()["code"] != second.json()["code"]
