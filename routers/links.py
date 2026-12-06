from datetime import datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

import models
from auth import require_api_key
from database import get_db
from dependencies import get_link_or_404
from schemas import LinkRequest, LinkResponse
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
