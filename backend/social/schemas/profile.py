
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class ProfileUpdate(BaseModel):
    full_name: str | None = Field(
        default=None,
        min_length=1,
        max_length=150,
    )
    profile_image: str | None = Field(
        default=None,
        max_length=500,
    )
    bio: str | None = Field(
        default=None,
        max_length=1000,
    )
    location: str | None = Field(
        default=None,
        max_length=200,
    )


class ProfileResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    full_name: str | None = None
    profile_image: str | None = None
    bio: str | None = None
    location: str | None = None


class ProfileDetailResponse(ProfileResponse):
    posts_count: int = 0


class ProfilePostResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: int
    content: str
    image_url: str | None = None
    video_url: str | None = None
    created_at: datetime


class ProfilePostsResponse(BaseModel):
    success: bool
    user_id: int
    page: int
    limit: int
    total: int
    posts: list[ProfilePostResponse]
