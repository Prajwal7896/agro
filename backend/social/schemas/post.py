
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field, model_validator


class PostCreate(BaseModel):
    content: str = Field(default="", max_length=5000)
    image_url: str | None = Field(default=None, max_length=500)
    video_url: str | None = Field(default=None, max_length=500)
    visibility: str = Field(
        default="public",
        pattern="^(public|followers|private)$",
    )

    @model_validator(mode="after")
    def validate_post_content(self):
        if not self.content.strip() and not self.image_url and not self.video_url:
            raise ValueError("A post must contain text, an image, or a video")
        return self


class PostUpdate(BaseModel):
    content: str | None = Field(default=None, max_length=5000)
    image_url: str | None = Field(default=None, max_length=500)
    video_url: str | None = Field(default=None, max_length=500)
    visibility: str | None = Field(
        default=None,
        pattern="^(public|followers|private)$",
    )


class PostResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    content: str
    image_url: str | None = None
    video_url: str | None = None
    visibility: str
    is_active: bool
    created_at: datetime


class FeedPostResponse(PostResponse):
    author_name: str | None = None
    author_image: str | None = None
    likes_count: int = 0
    comments_count: int = 0


class FeedResponse(BaseModel):
    success: bool
    page: int
    limit: int
    total: int
    total_pages: int
    posts: list[FeedPostResponse]
