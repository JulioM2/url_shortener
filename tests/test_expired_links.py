from datetime import UTC, datetime, timedelta

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

import models


async def add_link(
    db_session: AsyncSession, code: str, expires_at: datetime | None
) -> None:
    db_session.add(
        models.Link(code=code, target_url="https://example.com/", expires_at=expires_at)
    )
    await db_session.commit()


async def test_expired_link_returns_410(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    # The API refuses past expiry dates, so the expired link is inserted directly.
    await add_link(db_session, "old1234", datetime.now(UTC) - timedelta(seconds=1))

    response = await client.get("/old1234")

    assert response.status_code == 410
    assert response.json() == {"detail": "Link has expired"}
    assert "location" not in response.headers


async def test_link_that_expires_later_still_redirects(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    await add_link(db_session, "soon123", datetime.now(UTC) + timedelta(hours=1))

    response = await client.get("/soon123")

    assert response.status_code == 302
    assert response.headers["location"] == "https://example.com/"


async def test_link_without_expiry_still_redirects(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    await add_link(db_session, "never12", None)

    response = await client.get("/never12")

    assert response.status_code == 302


async def test_unknown_code_is_404_not_410(client: httpx.AsyncClient) -> None:
    response = await client.get("/nothere")

    assert response.status_code == 404
