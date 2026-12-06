from collections.abc import AsyncGenerator
from datetime import datetime
from typing import Any, ClassVar

from sqlalchemy import DateTime
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.orm import DeclarativeBase

from config import settings

# Every connection reports and returns times in UTC, whatever the server's time
# zone is, so API responses look the same in every environment.
CONNECT_ARGS = {"options": "-c timezone=UTC"}

engine = create_async_engine(settings.database_url, connect_args=CONNECT_ARGS)

AsyncSessionLocal = async_sessionmaker(
    engine, class_=AsyncSession, expire_on_commit=False
)


class Base(DeclarativeBase):
    type_annotation_map: ClassVar[dict[Any, Any]] = {datetime: DateTime(timezone=True)}


async def get_db() -> AsyncGenerator[AsyncSession, None]:
    async with AsyncSessionLocal() as session:
        yield session
