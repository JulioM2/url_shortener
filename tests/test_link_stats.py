from datetime import UTC, datetime, timedelta, timezone

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

import models

BRAZIL = timezone(timedelta(hours=-3))

# (when, referrer) for the link under test.
CLICKS = [
    (datetime(2026, 3, 1, 23, 30, tzinfo=UTC), "https://twitter.com/someone/status/1"),
    (datetime(2026, 3, 1, 23, 59, 59, tzinfo=UTC), "https://Twitter.com/other"),
    (datetime(2026, 3, 2, 0, 0, tzinfo=UTC), "https://news.example.org:8443/p?q=1"),
    (datetime(2026, 3, 2, 10, 0, tzinfo=UTC), None),
    (datetime(2026, 3, 4, 12, 0, tzinfo=UTC), "https://user:pw@twitter.com/x"),
    # 22:30 in Brazil on March 1st is already 01:30 UTC on March 2nd.
    (datetime(2026, 3, 1, 22, 30, tzinfo=BRAZIL), "not a url"),
]


@pytest.fixture
async def link(db_session: AsyncSession) -> models.Link:
    link = models.Link(code="abc1234", target_url="https://example.com/")
    other = models.Link(code="other12", target_url="https://example.org/")
    db_session.add_all([link, other])
    await db_session.flush()
    db_session.add_all(
        models.Click(link_id=link.id, clicked_at=when, referrer=referrer)
        for when, referrer in CLICKS
    )
    # A click on another link must never be counted for this one.
    db_session.add(
        models.Click(
            link_id=other.id, clicked_at=CLICKS[0][0], referrer="https://x.io/"
        )
    )
    await db_session.commit()
    return link


async def test_stats_have_exact_numbers(
    client: httpx.AsyncClient, link: models.Link
) -> None:
    response = await client.get("/api/links/abc1234/stats")

    assert response.status_code == 200
    assert response.json() == {
        "total_clicks": 6,
        # Days are UTC days, days without clicks (March 3rd) are left out.
        "clicks_per_day": [
            {"day": "2026-03-01", "clicks": 2},
            {"day": "2026-03-02", "clicks": 3},
            {"day": "2026-03-04", "clicks": 1},
        ],
        # Grouped by lower-case domain; clicks without a usable referrer are null.
        "top_referrers": [
            {"referrer": "twitter.com", "clicks": 3},
            {"referrer": None, "clicks": 2},
            {"referrer": "news.example.org", "clicks": 1},
        ],
    }


async def test_top_parameter_limits_the_referrers(
    client: httpx.AsyncClient, link: models.Link
) -> None:
    response = await client.get("/api/links/abc1234/stats", params={"top": 1})

    assert response.json()["top_referrers"] == [
        {"referrer": "twitter.com", "clicks": 3}
    ]


@pytest.mark.parametrize("top", [0, -1, 21, "many"])
async def test_top_parameter_is_validated(
    client: httpx.AsyncClient, link: models.Link, top: int | str
) -> None:
    response = await client.get("/api/links/abc1234/stats", params={"top": top})

    assert response.status_code == 422


async def test_link_without_clicks_has_empty_stats(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    db_session.add(models.Link(code="empty12", target_url="https://example.com/"))
    await db_session.commit()

    response = await client.get("/api/links/empty12/stats")

    assert response.status_code == 200
    assert response.json() == {
        "total_clicks": 0,
        "clicks_per_day": [],
        "top_referrers": [],
    }


async def test_stats_of_an_unknown_code_is_404(client: httpx.AsyncClient) -> None:
    response = await client.get("/api/links/nothere/stats")

    assert response.status_code == 404


async def test_stats_of_an_expired_link_are_still_available(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    db_session.add(
        models.Link(
            code="old1234",
            target_url="https://example.com/",
            expires_at=datetime.now(UTC) - timedelta(days=1),
        )
    )
    await db_session.commit()

    response = await client.get("/api/links/old1234/stats")

    assert response.status_code == 200


async def test_clicks_made_by_following_the_link_show_up_in_the_stats(
    client: httpx.AsyncClient, db_session: AsyncSession
) -> None:
    db_session.add(models.Link(code="live123", target_url="https://example.com/"))
    await db_session.commit()
    for _ in range(3):
        await client.get("/live123", headers={"Referer": "https://blog.dev/post"})

    stats = (await client.get("/api/links/live123/stats")).json()

    assert stats["total_clicks"] == 3
    assert stats["top_referrers"] == [{"referrer": "blog.dev", "clicks": 3}]
    assert sum(day["clicks"] for day in stats["clicks_per_day"]) == 3
