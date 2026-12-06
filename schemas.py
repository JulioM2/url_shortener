from datetime import UTC, date, datetime
from typing import Annotated

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    HttpUrl,
    UrlConstraints,
    computed_field,
    field_validator,
)

from config import settings

TargetUrl = Annotated[HttpUrl, UrlConstraints(max_length=2048)]

# Paths that already belong to the app. "/{code}" matches any single segment, so
# an alias with one of these names could never be reached (or would hide the page).
RESERVED_ALIASES = frozenset({"api", "docs", "redoc", "health", "hello"})


class LinkRequest(BaseModel):
    target_url: TargetUrl
    alias: str | None = Field(
        default=None,
        min_length=3,
        max_length=10,
        pattern=r"^[A-Za-z0-9_-]+$",
        description="Optional custom code: 3-10 letters, digits, '-' or '_'.",
    )
    expires_at: AwareDatetime | None = Field(
        default=None,
        description="Optional expiry. Must be in the future and include a time zone.",
    )

    @field_validator("alias")
    @classmethod
    def alias_must_not_be_reserved(cls, alias: str | None) -> str | None:
        if alias is not None and alias.lower() in RESERVED_ALIASES:
            raise ValueError("This alias is reserved")
        return alias

    @field_validator("expires_at")
    @classmethod
    def expires_at_must_be_in_the_future(
        cls, expires_at: datetime | None
    ) -> datetime | None:
        if expires_at is not None and expires_at <= datetime.now(UTC):
            raise ValueError("expires_at must be in the future")
        return expires_at


class LinkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    target_url: str
    code: str
    created_at: datetime
    expires_at: datetime | None

    @computed_field(description="Short URL")
    @property
    def short_url(self) -> str:
        return f"{settings.base_url.rstrip('/')}/{self.code}"


class DayCount(BaseModel):
    day: date = Field(description="The day, in UTC")
    clicks: int


class ReferrerCount(BaseModel):
    referrer: str | None = Field(
        description="Domain of the referring site, or null when there was none"
    )
    clicks: int


class LinkStats(BaseModel):
    total_clicks: int
    clicks_per_day: list[DayCount] = Field(
        description="Oldest first. Days without clicks are left out"
    )
    top_referrers: list[ReferrerCount] = Field(description="Most clicks first")
