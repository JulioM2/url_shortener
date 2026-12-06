from typing import Annotated

from fastapi import Depends, HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

import models
from database import get_db


async def get_link_or_404(
    code: str, db: Annotated[AsyncSession, Depends(get_db)]
) -> models.Link:
    """Find the link for the {code} in the path, or raise 404.

    This is the one place that decides what "no such link" means. It does not
    check expiry: the redirect answers 410 for an expired link, while the details
    and stats endpoints still show it to the API client.
    """
    link = await db.scalar(select(models.Link).where(models.Link.code == code))
    if link is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Link not found")
    return link
