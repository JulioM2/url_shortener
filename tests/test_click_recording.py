from datetime import UTC, datetime, timedelta

import httpx
import pytest
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

import models
from routers import redirect as redirect_router


@pytest.fixture
async def link(db_session: AsyncSession) -> models.Link:
    link = models.Link(code="abc1234", target_url="https://example.com/page")
    db_session.add(link)
    await db_session.commit()
    return link


async def all_clicks(db_session: AsyncSession) -> list[models.Click]:
    result = await db_session.scalars(select(models.Click).order_by(models.Click.id))
    return list(result)


async def test_three_visits_create_three_clicks_and_still_redirect(
    client: httpx.AsyncClient, db_session: AsyncSession, link: models.Link
) -> None:
    responses = [
        await client.get(
            "/abc1234",
            headers={"User-Agent": f"agent-{i}", "Referer": f"https://r{i}.com/p"},
        )
        for i in range(3)
    ]

    assert [r.status_code for r in responses] == [302, 302, 302]
    assert all(r.headers["location"] == "https://example.com/page" for r in responses)
    clicks = await all_clicks(db_session)
    assert [(c.link_id, c.user_agent, c.referrer) for c in clicks] == [
        (link.id, f"agent-{i}", f"https://r{i}.com/p") for i in range(3)
    ]


async def test_click_has_a_time(
    client: httpx.AsyncClient, db_session: AsyncSession, link: models.Link
) -> None:
    await client.get("/abc1234")

    (click,) = await all_clicks(db_session)

    assert click.clicked_at is not None


async def test_missing_headers_are_stored_as_null(
    client: httpx.AsyncClient, db_session: AsyncSession, link: models.Link
) -> None:
    request = client.build_request("GET", "/abc1234")
    del request.headers["user-agent"]

    response = await client.send(request)

    assert response.status_code == 302
    (click,) = await all_clicks(db_session)
    assert click.user_agent is None
    assert click.referrer is None


async def test_empty_headers_are_stored_as_null(
    client: httpx.AsyncClient, db_session: AsyncSession, link: models.Link
) -> None:
    await client.get("/abc1234", headers={"User-Agent": "", "Referer": ""})

    (click,) = await all_clicks(db_session)

    assert click.user_agent is None
    assert click.referrer is None


async def test_very_long_headers_are_cut_to_the_column_length(
    client: httpx.AsyncClient, db_session: AsyncSession, link: models.Link
) -> None:
    response = await client.get(
        "/abc1234",
        headers={"User-Agent": "u" * 2000, "Referer": "https://r.com/" + "p" * 5000},
    )

    assert response.status_code == 302
    (click,) = await all_clicks(db_session)
    assert click.user_agent == "u" * models.USER_AGENT_MAX_LENGTH
    assert click.referrer is not None
    assert len(click.referrer) == models.REFERRER_MAX_LENGTH


async def test_unknown_code_records_no_click(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    response = await client.get("/nothere")

    assert response.status_code == 404
    assert await db_session.scalar(select(func.count()).select_from(models.Click)) == 0


async def test_expired_link_records_no_click(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    db_session.add(
        models.Link(
            code="old1234",
            target_url="https://example.com/",
            expires_at=datetime.now(UTC) - timedelta(seconds=1),
        )
    )
    await db_session.commit()

    response = await client.get("/old1234")

    assert response.status_code == 410
    assert await db_session.scalar(select(func.count()).select_from(models.Click)) == 0


async def test_a_failure_while_recording_does_not_break_the_redirect(
    client: httpx.AsyncClient,
    link: models.Link,
    monkeypatch: pytest.MonkeyPatch,
    caplog: pytest.LogCaptureFixture,
) -> None:
    def broken_session():
        raise RuntimeError("database is down")

    monkeypatch.setattr(redirect_router, "AsyncSessionLocal", broken_session)

    response = await client.get("/abc1234")

    assert response.status_code == 302
    assert "Could not record click" in caplog.text
