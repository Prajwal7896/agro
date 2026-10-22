
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class StoryCreate(BaseModel):
    media_url: str = Field(min_length=1, max_length=500)
    media_type: str = Field(pattern="^(image|video)$")
    caption: str | None = Field(default=None, max_length=1000)


class StoryResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    media_url: str
    media_type: str
    caption: str | None = None
    expires_at: datetime
    is_active: bool
    created_at: datetime


class StoryListResponse(BaseModel):
    success: bool
    page: int
    limit: int
    total: int
    stories: list[StoryResponse]
