import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

import models
from main import app

HTTP_METHODS = {"get", "post", "put", "patch", "delete"}


def api_endpoints() -> list[tuple[str, str]]:
    """Every (method, path) under /api, read from the app's OpenAPI schema.

    Built from the schema so that a route added later is checked automatically.
    """
    paths = app.openapi()["paths"]
    return [
        (method.upper(), path.replace("{code}", "abc1234"))
        for path, operations in paths.items()
        if path.startswith("/api")
        for method in operations
        if method in HTTP_METHODS
    ]


def test_there_are_api_endpoints_to_check() -> None:
    assert ("POST", "/api/links") in api_endpoints()


@pytest.mark.parametrize(("method", "path"), api_endpoints())
async def test_api_endpoint_without_key_is_401(
    anonymous_client: httpx.AsyncClient, method: str, path: str
) -> None:
    response = await anonymous_client.request(method, path)

    assert response.status_code == 401


@pytest.mark.parametrize(("method", "path"), api_endpoints())
async def test_api_endpoint_with_wrong_key_is_401(
    anonymous_client: httpx.AsyncClient, method: str, path: str
) -> None:
    response = await anonymous_client.request(
        method, path, headers={"X-API-Key": "wrong"}
    )

    assert response.status_code == 401


async def test_api_endpoint_with_key_works(client: httpx.AsyncClient) -> None:
    response = await client.post("/api/links", json={"target_url": "https://a.com/"})

    assert response.status_code == 201


async def test_redirect_is_public(
    anonymous_client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    db_session.add(models.Link(code="public1", target_url="https://example.com/"))
    await db_session.commit()

    response = await anonymous_client.get("/public1")

    assert response.status_code == 302


async def test_docs_are_public(anonymous_client: httpx.AsyncClient) -> None:
    for path in ("/docs", "/openapi.json"):
        assert (await anonymous_client.get(path)).status_code == 200


def test_openapi_schema_documents_the_api_key() -> None:
    schemes = app.openapi()["components"]["securitySchemes"]

    assert {"type": "apiKey", "in": "header", "name": "X-API-Key"}.items() <= next(
        iter(schemes.values())
    ).items()


async def test_401_tells_the_client_which_scheme_to_use(
    anonymous_client: httpx.AsyncClient,
) -> None:
    response = await anonymous_client.post("/api/links")

    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "APIKey"
