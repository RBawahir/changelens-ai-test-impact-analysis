from fastapi import Depends, Header, HTTPException
from sqlalchemy.orm import Session

from .database import get_db
from .security import decode_access_token
from . import models


def get_current_user(
    authorization: str | None = Header(default=None),
    db: Session = Depends(get_db),
) -> models.User:
    if not authorization or not authorization.lower().startswith("bearer "):
        raise HTTPException(status_code=401, detail="Missing or malformed Authorization header")
    token = authorization.split(" ", 1)[1].strip()
    user_id = decode_access_token(token)
    if user_id is None:
        raise HTTPException(status_code=401, detail="Invalid or expired token")
    user = db.query(models.User).filter(models.User.id == user_id).first()
    if user is None:
        raise HTTPException(status_code=401, detail="User no longer exists")
    return user


def owned_book_or_404(book_id: int, db: Session, user: models.User, include_archived: bool = False) -> models.Book:
    """Archived books (CR-001) are only reachable through the archive/restore
    endpoints; every other endpoint treats them as not found (AMB-05)."""
    query = db.query(models.Book).filter(models.Book.id == book_id, models.Book.owner_id == user.id)
    if not include_archived:
        query = query.filter(models.Book.archived_at.is_(None))
    book = query.first()
    if book is None:
        raise HTTPException(status_code=404, detail="Book not found")
    return book


def owned_shelf_or_404(shelf_id: int, db: Session, user: models.User) -> models.Shelf:
    shelf = (
        db.query(models.Shelf)
        .filter(models.Shelf.id == shelf_id, models.Shelf.owner_id == user.id)
        .first()
    )
    if shelf is None:
        raise HTTPException(status_code=404, detail="Shelf not found")
    return shelf
