from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import Optional
from app.core.deps import get_db, get_current_user
from app.models.post import Post
from app.models.user import User
from app.schemas.post import PostCreate, PostUpdate, PostSummary, PostDetail

router = APIRouter(prefix="/api/posts", tags=["posts"])


@router.get("", response_model=list[PostSummary])
def list_posts(
    skip: int = Query(0, ge=0),
    limit: int = Query(20, ge=1, le=100),
    tag: Optional[str] = None,
    db: Session = Depends(get_db),
):
    posts = db.query(Post).order_by(Post.date.desc()).offset(skip).limit(limit).all()
    if tag:
        posts = [p for p in posts if tag in (p.tags or [])]
    return posts


@router.get("/{slug}", response_model=PostDetail)
def get_post(slug: str, db: Session = Depends(get_db)):
    post = db.query(Post).filter(Post.slug == slug).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    return post


@router.post("/{slug}/view", status_code=status.HTTP_204_NO_CONTENT)
def increment_view(slug: str, db: Session = Depends(get_db)):
    post = db.query(Post).filter(Post.slug == slug).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    post.view_count = (post.view_count or 0) + 1
    db.commit()


@router.post("", response_model=PostDetail, status_code=status.HTTP_201_CREATED)
def create_post(
    data: PostCreate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    if db.query(Post).filter(Post.slug == data.slug).first():
        raise HTTPException(status_code=409, detail="Slug already exists")
    post = Post(**data.model_dump())
    db.add(post)
    db.commit()
    db.refresh(post)
    return post


@router.put("/{slug}", response_model=PostDetail)
def update_post(
    slug: str,
    data: PostUpdate,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    post = db.query(Post).filter(Post.slug == slug).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")

    values = data.model_dump(exclude_none=True)

    new_slug = values.get("slug")
    if new_slug and new_slug != post.slug:
        if db.query(Post).filter(Post.slug == new_slug).first():
            raise HTTPException(status_code=409, detail="Slug already exists")

    for field, value in values.items():
        setattr(post, field, value)
    db.commit()
    db.refresh(post)
    return post


@router.delete("/{slug}", status_code=status.HTTP_204_NO_CONTENT)
def delete_post(
    slug: str,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_user),
):
    post = db.query(Post).filter(Post.slug == slug).first()
    if not post:
        raise HTTPException(status_code=404, detail="Post not found")
    db.delete(post)
    db.commit()


##좋아요 기능 추가
@router.post("/{slug}/like", status_code=status.HTTP_204_NO_CONTENT)
def like_post(slug: str, db: Session = Depends(get_db)):
    post = db.query(Post).filter(Post.slug == slug).first()
    if not post:
        raise HTTPException(status_code=404, detail='Post not found')
    post.like_count = (post.like_count or 0) + 1
    db.commit()

@router.delete("/{slug}/like", status_code=status.HTTP_204_NO_CONTENT)
def unlike_post(slug: str, db: Session = Depends(get_db)):
    post = db.query(Post).filter(Post.slug == slug).first()
    if not post:
        raise HTTPException(status_code=404, detail='Post not found')
    post.like_count = max(0, (post.like_count or 0) - 1)
    db.commit()
