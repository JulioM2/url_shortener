from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import Date, cast, func, literal_column, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

import models
from auth import require_api_key
from database import get_db
from dependencies import get_link_or_404
from schemas import DayCount, LinkRequest, LinkResponse, LinkStats, ReferrerCount
from utils import random_code

router = APIRouter(
    prefix="/api/links",
    tags=["links"],
    # Applied to the whole router, so a route added later is protected automatically.
    dependencies=[Depends(require_api_key)],
)

UNIQUE_VIOLATION = "23505"  # PostgreSQL error code for a unique constraint violation
MAX_CODE_ATTEMPTS = 5


def is_unique_violation(error: IntegrityError) -> bool:
    return getattr(error.orig, "sqlstate", None) == UNIQUE_VIOLATION


async def save_link(
    db: AsyncSession, code: str, target_url: str, expires_at: datetime | None
) -> models.Link | None:
    """Insert a link, returning None if the code is already taken."""
    link = models.Link(code=code, target_url=target_url, expires_at=expires_at)
    db.add(link)
    try:
        await db.commit()
    except IntegrityError as error:
        # The failed transaction must be undone before the session is used again.
        await db.rollback()
        if not is_unique_violation(error):
            raise
        return None
    return link


@router.post("", response_model=LinkResponse, status_code=status.HTTP_201_CREATED)
async def create_link(
    client_link: LinkRequest, db: Annotated[AsyncSession, Depends(get_db)]
) -> models.Link:
    target_url = str(client_link.target_url)

    if client_link.alias is not None:
        # The client chose this code, so if it is taken they need to know.
        link = await save_link(
            db, client_link.alias, target_url, client_link.expires_at
        )
        if link is None:
            raise HTTPException(status.HTTP_409_CONFLICT, detail="Alias already taken")
        return link

    # The client chose nothing, so a collision is ours to solve: try another code.
    for _ in range(MAX_CODE_ATTEMPTS):
        link = await save_link(db, random_code(), target_url, client_link.expires_at)
        if link is not None:
            return link
    raise HTTPException(
        status.HTTP_503_SERVICE_UNAVAILABLE,
        detail="Could not generate a unique code, please try again",
    )


@router.get("/{code}", response_model=LinkResponse)
async def get_link(
    link: Annotated[models.Link, Depends(get_link_or_404)],
) -> models.Link:
    return link


# The domain part of a URL: skips "scheme://" and any "user:password@", and stops
# at the port, path, query or fragment. The first group is what substring() returns.
# literal_column puts the text in the SQL itself: as a bound parameter it would be
# a different parameter in SELECT and in GROUP BY, and PostgreSQL would not see the
# two expressions as the same one.
DOMAIN_PATTERN = literal_column("'^[a-zA-Z][a-zA-Z0-9+.-]*://(?:[^/?#@]*@)?([^/?#:]+)'")


@router.get("/{code}/stats", response_model=LinkStats)
async def get_link_stats(
    link: Annotated[models.Link, Depends(get_link_or_404)],
    db: Annotated[AsyncSession, Depends(get_db)],
    top: Annotated[
        int, Query(ge=1, le=20, description="How many top referrers to return")
    ] = 5,
) -> LinkStats:
    # The database does the counting; only the finished numbers reach Python.
    this_link = models.Click.link_id == link.id

    total_clicks = await db.scalar(
        select(func.count()).select_from(models.Click).where(this_link)
    )

    # timezone('UTC', ...) turns the stored instant into a UTC clock time, so a day
    # always means a UTC day, whatever the server's time zone is.
    day = cast(func.timezone(literal_column("'UTC'"), models.Click.clicked_at), Date)
    per_day = await db.execute(
        select(day.label("day"), func.count().label("clicks"))
        .where(this_link)
        .group_by(day)
        .order_by(day)
    )

    domain = func.lower(func.substring(models.Click.referrer, DOMAIN_PATTERN))
    clicks = func.count().label("clicks")
    referrers = await db.execute(
        select(domain.label("referrer"), clicks)
        .where(this_link)
        .group_by(domain)
        # The domain only breaks ties, so the order is the same on every call.
        .order_by(clicks.desc(), domain)
        .limit(top)
    )

    return LinkStats(
        total_clicks=total_clicks or 0,
        clicks_per_day=[DayCount(day=row.day, clicks=row.clicks) for row in per_day],
        top_referrers=[
            ReferrerCount(referrer=row.referrer, clicks=row.clicks) for row in referrers
        ],
    )
