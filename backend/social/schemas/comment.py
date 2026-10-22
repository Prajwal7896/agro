
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field


class CommentCreate(BaseModel):
    content: str = Field(
        min_length=1,
        max_length=2000,
    )


class CommentUpdate(BaseModel):
    content: str = Field(
        min_length=1,
        max_length=2000,
    )


class CommentResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    post_id: int
    user_id: int
    content: str
    created_at: datetime


class CommentListResponse(BaseModel):
    success: bool
    total: int
    page: int
    limit: int
    comments: list[CommentResponse]
