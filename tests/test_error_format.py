"""Every error the API can produce has the same shape: {"detail": ...}."""

from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

import models
from routers import links as links_router


@pytest.fixture
async def existing_links(db_session: AsyncSession) -> None:
    db_session.add_all(
        [
            models.Link(code="taken12", target_url="https://example.com/"),
            models.Link(
                code="old1234",
                target_url="https://example.com/",
                expires_at=datetime.now(UTC) - timedelta(days=1),
            ),
        ]
    )
    await db_session.commit()


async def test_401_missing_key(anonymous_client: httpx.AsyncClient) -> None:
    response = await anonymous_client.get("/api/links/taken12")

    assert response.status_code == 401
    assert response.json() == {"detail": "Invalid or missing API key"}


async def test_404_unknown_code_on_redirect(client: httpx.AsyncClient) -> None:
    response = await client.get("/nothere")

    assert response.status_code == 404
    assert response.json() == {"detail": "Link not found"}


async def test_404_unknown_code_on_api(client: httpx.AsyncClient) -> None:
    for path in ("/api/links/nothere", "/api/links/nothere/stats"):
        response = await client.get(path)

        assert response.status_code == 404
        assert response.json() == {"detail": "Link not found"}


async def test_404_unknown_path(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/nothing/here")

    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


async def test_405_wrong_method(client: httpx.AsyncClient) -> None:
    response = await client.delete("/api/links")

    assert response.status_code == 405
    assert response.json() == {"detail": "Method Not Allowed"}


@pytest.mark.usefixtures("existing_links")
async def test_409_alias_taken(client: httpx.AsyncClient) -> None:
    response = await client.post(
        "/api/links", json={"target_url": "https://a.com/", "alias": "taken12"}
    )

    assert response.status_code == 409
    assert response.json() == {"detail": "Alias already taken"}


@pytest.mark.usefixtures("existing_links")
async def test_410_expired_link(client: httpx.AsyncClient) -> None:
    response = await client.get("/old1234")

    assert response.status_code == 410
    assert response.json() == {"detail": "Link has expired"}


async def test_422_validation_error_names_the_field(
    client: httpx.AsyncClient,
) -> None:
    response = await client.post("/api/links", json={"target_url": "not a url"})

    assert response.status_code == 422
    (error,) = response.json()["detail"]
    assert error["loc"] == ["body", "target_url"]
    assert error["msg"]


@pytest.mark.usefixtures("existing_links")
async def test_503_no_unique_code_found(
    client: httpx.AsyncClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(links_router, "random_code", lambda: "taken12")

    response = await client.post("/api/links", json={"target_url": "https://a.com/"})

    assert response.status_code == 503
    assert response.json() == {
        "detail": "Could not generate a unique code, please try again"
    }
