import asyncio

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

import models


async def create(client: httpx.AsyncClient, alias: str, url: str) -> httpx.Response:
    return await client.post("/api/links", json={"target_url": url, "alias": alias})


async def test_taken_alias_returns_409(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    first = await create(client, "promo", "https://example.com/first")
    second = await create(client, "promo", "https://example.com/second")

    assert first.status_code == 201
    assert second.status_code == 409
    assert second.json() == {"detail": "Alias already taken"}

    links = (await db_session.scalars(select(models.Link))).all()
    assert [(link.code, link.target_url) for link in links] == [
        ("promo", "https://example.com/first")
    ]


async def test_original_link_is_unchanged_after_a_conflict(
    client: httpx.AsyncClient,
) -> None:
    await create(client, "promo", "https://example.com/first")
    await create(client, "promo", "https://example.com/second")

    response = await client.get("/promo")

    assert response.headers["location"] == "https://example.com/first"


async def test_api_keeps_working_after_a_conflict(client: httpx.AsyncClient) -> None:
    await create(client, "promo", "https://example.com/")
    await create(client, "promo", "https://example.com/")

    response = await create(client, "other", "https://example.com/")

    assert response.status_code == 201


async def test_two_simultaneous_requests_for_the_same_alias(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    responses = await asyncio.gather(
        *(create(client, "race", f"https://example.com/{i}") for i in range(5))
    )

    assert sorted(response.status_code for response in responses) == [
        201,
        409,
        409,
        409,
        409,
    ]
    count = await db_session.scalar(
        select(func.count()).select_from(models.Link).where(models.Link.code == "race")
    )
    assert count == 1
