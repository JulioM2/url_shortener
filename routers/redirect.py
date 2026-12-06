import logging
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, BackgroundTasks, Depends, Header, HTTPException, status
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

import models
from database import AsyncSessionLocal, get_db

logger = logging.getLogger(__name__)

router = APIRouter()


def clean_header(value: str | None, max_length: int) -> str | None:
    """Treat an empty header as missing, and cut a long one to the column length."""
    return value[:max_length] if value else None


async def record_click(
    link_id: int, user_agent: str | None, referrer: str | None
) -> None:
    """Save one click. Runs after the redirect response has been sent.

    It opens its own session instead of reusing the request's one, so it does not
    depend on when FastAPI closes the request's session (that has changed between
    FastAPI versions). Losing a click is acceptable, so a failure is logged and
    never reaches the visitor.
    """
    try:
        async with AsyncSessionLocal() as session:
            session.add(
                models.Click(
                    link_id=link_id,
                    user_agent=clean_header(user_agent, models.USER_AGENT_MAX_LENGTH),
                    referrer=clean_header(referrer, models.REFERRER_MAX_LENGTH),
                )
            )
            await session.commit()
    except Exception:
        logger.exception("Could not record click for link %s", link_id)


@router.get("/{code}", response_class=RedirectResponse)
async def redirect_to_target(
    code: str,
    db: Annotated[AsyncSession, Depends(get_db)],
    background_tasks: BackgroundTasks,
    user_agent: Annotated[str | None, Header()] = None,
    # The HTTP header really is spelled "Referer" (a historic typo in the standard).
    referer: Annotated[str | None, Header()] = None,
) -> RedirectResponse:
    link = await db.scalar(select(models.Link).where(models.Link.code == code))
    if link is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Link not found")
    # Checked when the link is opened, so expiry is exact to the second and needs
    # no cleanup job.
    if link.expires_at is not None and link.expires_at <= datetime.now(UTC):
        raise HTTPException(status.HTTP_410_GONE, detail="Link has expired")

    # Only successful redirects are counted, and the visitor does not wait for it.
    background_tasks.add_task(record_click, link.id, user_agent, referer)
    return RedirectResponse(link.target_url, status_code=status.HTTP_302_FOUND)
