import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

import models


@pytest.mark.parametrize(
    "bad_url",
    [
        "javascript:alert(1)",
        "ftp://example.com/file.txt",
        "file:///etc/passwd",
        "data:text/html,<script>alert(1)</script>",
        "not a url",
        "example.com",
        "",
    ],
)
async def test_only_http_and_https_urls_are_accepted(
    client: httpx.AsyncClient, db_session: AsyncSession, bad_url: str
) -> None:
    response = await client.post("/api/links", json={"target_url": bad_url})

    assert response.status_code == 422
    count = await db_session.scalar(select(func.count()).select_from(models.Link))
    assert count == 0


@pytest.mark.parametrize(
    "good_url", ["http://example.com/", "https://example.com/a?b=c"]
)
async def test_http_and_https_urls_are_accepted(
    client: httpx.AsyncClient, good_url: str
) -> None:
    response = await client.post("/api/links", json={"target_url": good_url})

    assert response.status_code == 201


async def test_missing_target_url_is_rejected(client: httpx.AsyncClient) -> None:
    response = await client.post("/api/links", json={})

    assert response.status_code == 422


async def test_url_longer_than_the_column_is_rejected(
    client: httpx.AsyncClient,
) -> None:
    url = "https://example.com/" + "a" * 2040  # 2060 characters

    response = await client.post("/api/links", json={"target_url": url})

    assert response.status_code == 422


async def test_url_of_exactly_2048_characters_is_accepted(
    client: httpx.AsyncClient,
) -> None:
    url = "https://example.com/" + "a" * (2048 - len("https://example.com/"))

    response = await client.post("/api/links", json={"target_url": url})

    assert response.status_code == 201
