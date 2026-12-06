from collections.abc import AsyncIterator

import httpx
import pytest
from fastapi import Depends, FastAPI

from auth import require_api_key
from config import settings

API_KEY = settings.api_key.get_secret_value()


@pytest.fixture
async def auth_client() -> AsyncIterator[httpx.AsyncClient]:
    """A client for a tiny app with one route that needs the API key."""
    app = FastAPI()

    @app.get("/protected", dependencies=[Depends(require_api_key)])
    async def protected() -> dict[str, str]:
        return {"ok": "yes"}

    transport = httpx.ASGITransport(app=app)
    async with httpx.AsyncClient(transport=transport, base_url="http://test") as client:
        yield client


async def test_missing_key_is_401(auth_client: httpx.AsyncClient) -> None:
    response = await auth_client.get("/protected")

    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid or missing API key"}


@pytest.mark.parametrize(
    "key", ["wrong", "", API_KEY + "x", API_KEY[:-1], API_KEY.upper()]
)
async def test_wrong_key_is_401(auth_client: httpx.AsyncClient, key: str) -> None:
    response = await auth_client.get("/protected", headers={"X-API-Key": key})

    assert response.status_code == 401


async def test_non_ascii_key_is_401_not_a_crash(auth_client: httpx.AsyncClient) -> None:
    response = await auth_client.get(
        "/protected", headers={"X-API-Key": "caf\u00e9".encode()}
    )

    assert response.status_code == 401


async def test_correct_key_is_accepted(auth_client: httpx.AsyncClient) -> None:
    response = await auth_client.get("/protected", headers={"X-API-Key": API_KEY})

    assert response.status_code == 200
    assert response.json() == {"ok": "yes"}
