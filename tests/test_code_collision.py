from collections.abc import Callable, Iterator

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

import models
from routers import links as links_router


def fake_codes(*codes: str) -> Callable[[], str]:
    """A replacement for random_code that returns the given codes in order.

    After the list is used up it keeps returning the last one.
    """
    remaining: Iterator[str] = iter(codes)
    last = codes[-1]

    def fake() -> str:
        nonlocal last
        last = next(remaining, last)
        return last

    return fake


@pytest.fixture
async def taken_link(db_session: AsyncSession) -> models.Link:
    link = models.Link(code="taken12", target_url="https://example.com/original")
    db_session.add(link)
    await db_session.commit()
    return link


async def test_generated_code_collision_is_retried(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    taken_link: models.Link,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(links_router, "random_code", fake_codes("taken12", "fresh99"))

    response = await client.post("/api/links", json={"target_url": "https://a.com/"})

    assert response.status_code == 201
    assert response.json()["code"] == "fresh99"
    codes = (await db_session.scalars(select(models.Link.code))).all()
    assert sorted(codes) == ["fresh99", "taken12"]


async def test_gives_up_with_503_when_every_attempt_collides(
    client: httpx.AsyncClient,
    db_session: AsyncSession,
    taken_link: models.Link,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls = 0

    def always_taken() -> str:
        nonlocal calls
        calls += 1
        return "taken12"

    monkeypatch.setattr(links_router, "random_code", always_taken)

    response = await client.post("/api/links", json={"target_url": "https://a.com/"})

    assert response.status_code == 503
    assert response.json() == {
        "detail": "Could not generate a unique code, please try again"
    }
    assert calls == links_router.MAX_CODE_ATTEMPTS
    count = await db_session.scalar(select(func.count()).select_from(models.Link))
    assert count == 1


async def test_taken_alias_is_not_retried(
    client: httpx.AsyncClient,
    taken_link: models.Link,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(links_router, "random_code", fake_codes("fresh99"))

    response = await client.post(
        "/api/links", json={"target_url": "https://a.com/", "alias": "taken12"}
    )

    assert response.status_code == 409
