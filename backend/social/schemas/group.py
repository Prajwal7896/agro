
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class GroupCreate(BaseModel):
    name: str = Field(min_length=3, max_length=150)
    description: str | None = Field(default=None, max_length=3000)
    cover_image: str | None = Field(default=None, max_length=500)
    is_private: bool = False


class GroupUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=3, max_length=150)
    description: str | None = Field(default=None, max_length=3000)
    cover_image: str | None = Field(default=None, max_length=500)
    is_private: bool | None = None


class GroupResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    name: str
    slug: str
    description: str | None = None
    cover_image: str | None = None
    created_by: int
    is_private: bool
    is_active: bool
    created_at: datetime


class GroupMemberResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    group_id: int
    user_id: int
    role: str
    joined_at: datetime


class GroupListResponse(BaseModel):
    success: bool
    total: int
    page: int
    limit: int
    groups: list[GroupResponse]
