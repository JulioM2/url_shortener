from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.responses import RedirectResponse
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

import models
from database import get_db

router = APIRouter()


@router.get("/{code}", response_class=RedirectResponse)
async def redirect_to_target(
    code: str, db: Annotated[AsyncSession, Depends(get_db)]
) -> RedirectResponse:
    link = await db.scalar(select(models.Link).where(models.Link.code == code))
    if link is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, detail="Link not found")
    # Checked when the link is opened, so expiry is exact to the second and needs
    # no cleanup job.
    if link.expires_at is not None and link.expires_at <= datetime.now(UTC):
        raise HTTPException(status.HTTP_410_GONE, detail="Link has expired")
    return RedirectResponse(link.target_url, status_code=status.HTTP_302_FOUND)
