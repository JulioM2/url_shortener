from datetime import UTC, datetime

import pytest
from sqlalchemy import delete, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

import models


@pytest.fixture
async def link(db_session: AsyncSession) -> models.Link:
    link = models.Link(code="abc1234", target_url="https://example.com/")
    db_session.add(link)
    await db_session.commit()
    return link


async def test_click_stores_time_user_agent_and_referrer(
    db_session: AsyncSession, link: models.Link
) -> None:
    before = datetime.now(UTC)
    db_session.add(
        models.Click(
            link_id=link.id, user_agent="curl/8.0", referrer="https://news.site/post"
        )
    )
    await db_session.commit()

    click = await db_session.scalar(select(models.Click))

    assert click is not None
    assert click.link_id == link.id
    assert click.user_agent == "curl/8.0"
    assert click.referrer == "https://news.site/post"
    assert click.clicked_at >= before


async def test_user_agent_and_referrer_are_optional(
    db_session: AsyncSession, link: models.Link
) -> None:
    db_session.add(models.Click(link_id=link.id))
    await db_session.commit()

    click = await db_session.scalar(select(models.Click))

    assert click is not None
    assert click.user_agent is None
    assert click.referrer is None


async def test_click_must_belong_to_an_existing_link(db_session: AsyncSession) -> None:
    db_session.add(models.Click(link_id=999))

    with pytest.raises(IntegrityError):
        await db_session.commit()


async def test_deleting_a_link_deletes_its_clicks(
    db_session: AsyncSession, link: models.Link
) -> None:
    db_session.add_all([models.Click(link_id=link.id) for _ in range(3)])
    await db_session.commit()

    await db_session.execute(delete(models.Link).where(models.Link.id == link.id))
    await db_session.commit()

    count = await db_session.scalar(select(func.count()).select_from(models.Click))
    assert count == 0
