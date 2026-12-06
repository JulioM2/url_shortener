from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

import models
from config import settings


async def test_details_of_an_existing_link(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    expires_at = datetime.now(UTC) + timedelta(days=1)
    db_session.add(
        models.Link(
            code="abc1234", target_url="https://example.com/page", expires_at=expires_at
        )
    )
    await db_session.commit()

    response = await client.get("/api/links/abc1234")

    assert response.status_code == 200
    body = response.json()
    assert body["code"] == "abc1234"
    assert body["target_url"] == "https://example.com/page"
    assert body["short_url"] == f"{settings.base_url.rstrip('/')}/abc1234"
    assert datetime.fromisoformat(body["expires_at"]) == expires_at
    assert body["created_at"]


async def test_details_of_an_unknown_code_is_404(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/links/nothere")

    assert response.status_code == 404
    assert response.json() == {"detail": "Link not found"}


async def test_details_of_an_expired_link_are_still_available(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    db_session.add(
        models.Link(
            code="old1234",
            target_url="https://example.com/",
            expires_at=datetime.now(UTC) - timedelta(days=1),
        )
    )
    await db_session.commit()

    assert (await client.get("/api/links/old1234")).status_code == 200
    assert (await client.get("/old1234")).status_code == 410


async def test_details_do_not_count_as_a_click(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    db_session.add(models.Link(code="abc1234", target_url="https://example.com/"))
    await db_session.commit()

    await client.get("/api/links/abc1234")

    count = await db_session.scalar(select(func.count()).select_from(models.Click))
    assert count == 0
