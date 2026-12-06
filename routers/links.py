from typing import Annotated

from fastapi import APIRouter, Depends, status
from sqlalchemy.ext.asyncio import AsyncSession

import models
from database import get_db
from schemas import LinkRequest, LinkResponse
from utils import random_code

router = APIRouter()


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
    await db.commit()
    return new_link
