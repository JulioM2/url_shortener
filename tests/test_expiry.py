from datetime import UTC, datetime, timedelta, timezone

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

import models


async def create(client: httpx.AsyncClient, expires_at: str | None) -> httpx.Response:
    return await client.post(
        "/api/links",
        json={"target_url": "https://example.com/", "expires_at": expires_at},
    )


async def test_link_without_expiry_never_expires(client: httpx.AsyncClient) -> None:
    omitted = await client.post(
        "/api/links", json={"target_url": "https://example.com/"}
    )
    null = await create(client, None)

    assert omitted.status_code == null.status_code == 201
    assert omitted.json()["expires_at"] is None
    assert null.json()["expires_at"] is None


async def test_future_expiry_is_accepted_and_stored(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    expires_at = datetime.now(UTC) + timedelta(days=1)

    response = await create(client, expires_at.isoformat())

    assert response.status_code == 201
    assert datetime.fromisoformat(response.json()["expires_at"]) == expires_at
    link = await db_session.scalar(select(models.Link))
    assert link is not None
    assert link.expires_at == expires_at


@pytest.mark.parametrize(
    "delta", [timedelta(days=-1), timedelta(seconds=-1), timedelta(0)]
)
async def test_expiry_in_the_past_is_rejected(
    client: httpx.AsyncClient, db_session: AsyncSession, delta: timedelta
) -> None:
    response = await create(client, (datetime.now(UTC) + delta).isoformat())

    assert response.status_code == 422
    assert await db_session.scalar(select(models.Link)) is None


async def test_expiry_without_a_time_zone_is_rejected(
    client: httpx.AsyncClient,
) -> None:
    naive = (datetime.now(UTC) + timedelta(days=1)).replace(tzinfo=None).isoformat()

    response = await create(client, naive)

    assert response.status_code == 422


async def test_expiry_with_another_time_zone_is_the_same_instant(
    client: httpx.AsyncClient,
) -> None:
    expires_at = datetime.now(UTC) + timedelta(days=1)
    brazil = expires_at.astimezone(timezone(timedelta(hours=-3)))

    response = await create(client, brazil.isoformat())

    assert response.status_code == 201
    assert datetime.fromisoformat(response.json()["expires_at"]) == expires_at


async def test_expiry_with_z_suffix_is_accepted(client: httpx.AsyncClient) -> None:
    expires_at = (datetime.now(UTC) + timedelta(days=1)).strftime("%Y-%m-%dT%H:%M:%SZ")

    response = await create(client, expires_at)

    assert response.status_code == 201


@pytest.mark.parametrize("value", ["tomorrow", "2030-13-45T00:00:00Z", "", 12345])
async def test_invalid_expiry_is_rejected(
    client: httpx.AsyncClient, value: str | int
) -> None:
    response = await client.post(
        "/api/links", json={"target_url": "https://example.com/", "expires_at": value}
    )

    assert response.status_code == 422
