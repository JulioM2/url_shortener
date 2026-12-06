from datetime import datetime
from typing import Annotated

from pydantic import (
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

    @field_validator("alias")
    @classmethod
    def alias_must_not_be_reserved(cls, alias: str | None) -> str | None:
        if alias is not None and alias.lower() in RESERVED_ALIASES:
            raise ValueError("This alias is reserved")
        return alias


class LinkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    target_url: str
    code: str
    created_at: datetime

    @computed_field(description="Short URL")
    @property
    def short_url(self) -> str:
        return f"{settings.base_url.rstrip('/')}/{self.code}"
