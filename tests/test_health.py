from collections.abc import AsyncIterator

import httpx
import pytest
from sqlalchemy.exc import OperationalError
from sqlalchemy.ext.asyncio import AsyncSession

from database import get_db
from main import app


async def test_health_reports_ok_without_an_api_key(
    anonymous_client: httpx.AsyncClient,
) -> None:
    response = await anonymous_client.get("/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


async def test_health_is_not_mistaken_for_a_short_code(
    anonymous_client: httpx.AsyncClient,
) -> None:
    response = await anonymous_client.get("/health")

    assert response.json() != {"detail": "Link not found"}


async def test_health_is_503_when_the_database_is_unreachable(
    anonymous_client: httpx.AsyncClient, caplog: pytest.LogCaptureFixture
) -> None:
    class BrokenSession:
        async def execute(self, *args: object, **kwargs: object) -> None:
            raise OperationalError("SELECT 1", {}, Exception("connection refused"))

    async def broken_get_db() -> AsyncIterator[AsyncSession]:
        yield BrokenSession()  # type: ignore[misc]

    app.dependency_overrides[get_db] = broken_get_db

    response = await anonymous_client.get("/health")

    assert response.status_code == 503
    assert response.json() == {"detail": "Database unavailable"}
    assert "Health check failed" in caplog.text
