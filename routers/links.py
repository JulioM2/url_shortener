from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

import models
from database import get_db
from schemas import LinkRequest, LinkResponse
from utils import random_code

router = APIRouter()

UNIQUE_VIOLATION = "23505"  # PostgreSQL error code for a unique constraint violation


def is_unique_violation(error: IntegrityError) -> bool:
    return getattr(error.orig, "sqlstate", None) == UNIQUE_VIOLATION


@router.post(
    "/api/links", response_model=LinkResponse, status_code=status.HTTP_201_CREATED
)
async def create_link(
    client_link: LinkRequest, db: Annotated[AsyncSession, Depends(get_db)]
) -> models.Link:
    new_link = models.Link(
        code=client_link.alias or random_code(),
        target_url=str(client_link.target_url),
    )
    db.add(new_link)
    try:
        await db.commit()
    except IntegrityError as error:
        # The failed transaction must be undone before the session is used again.
        await db.rollback()
        if client_link.alias is None or not is_unique_violation(error):
            raise
        raise HTTPException(
            status.HTTP_409_CONFLICT, detail="Alias already taken"
        ) from error
    return new_link
