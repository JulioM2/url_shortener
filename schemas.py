from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, ConfigDict, HttpUrl, UrlConstraints, computed_field

from config import settings

TargetUrl = Annotated[HttpUrl, UrlConstraints(max_length=2048)]


class LinkRequest(BaseModel):
    target_url: TargetUrl


class LinkResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    target_url: str
    code: str
    created_at: datetime

    @computed_field(description="Short URL")
    @property
    def short_url(self) -> str:
        return f"{settings.base_url.rstrip('/')}/{self.code}"
