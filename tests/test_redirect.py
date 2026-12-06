import httpx
from sqlalchemy.ext.asyncio import AsyncSession

import models


async def test_redirect_goes_to_the_target(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    db_session.add(models.Link(code="abc1234", target_url="https://example.com/page"))
    await db_session.commit()

    response = await client.get("/abc1234")

    assert response.status_code == 302
    assert response.headers["location"] == "https://example.com/page"


async def test_created_link_can_be_followed(client: httpx.AsyncClient) -> None:
    created = await client.post(
        "/api/links", json={"target_url": "https://example.com/created"}
    )

    response = await client.get(f"/{created.json()['code']}")

    assert response.status_code == 302
    assert response.headers["location"] == "https://example.com/created"


async def test_unknown_code_returns_404(client: httpx.AsyncClient) -> None:
    response = await client.get("/doesnotexist")

    assert response.status_code == 404
    assert response.json() == {"detail": "Link not found"}


async def test_docs_still_work_next_to_the_redirect_route(
    client: httpx.AsyncClient,
) -> None:
    for path in ("/docs", "/openapi.json", "/health"):
        response = await client.get(path)
        assert response.status_code == 200, path
