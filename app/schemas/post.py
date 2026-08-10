from pydantic import BaseModel
from typing import Optional
from datetime import datetime


class PostCreate(BaseModel):
    title: str
    slug: str
    excerpt: str
    content: str
    date: str
    tags: list[str] = []


class PostUpdate(BaseModel):
    title: Optional[str] = None
    slug: Optional[str] = None
    excerpt: Optional[str] = None
    content: Optional[str] = None
    date: Optional[str] = None
    tags: Optional[list[str]] = None


class PostSummary(BaseModel):
    id: int
    title: str
    slug: str
    excerpt: str
    date: str
    tags: list[str]
    view_count: int
    created_at: datetime
    updated_at: Optional[datetime] = None

    model_config = {"from_attributes": True}


class PostDetail(PostSummary):
    content: str
    like_count: int
