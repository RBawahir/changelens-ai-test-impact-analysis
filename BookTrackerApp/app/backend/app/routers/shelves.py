"""FR-11: shelf management."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db
from ..deps import get_current_user, owned_shelf_or_404
from ..errors import AppError

router = APIRouter(prefix="/api/shelves", tags=["shelves"])


@router.post("", response_model=schemas.ShelfOut, status_code=201)
def create_shelf(
    payload: schemas.ShelfCreate,
    db: Session = Depends(get_db), user: models.User = Depends(get_current_user),
):
    name = payload.name.strip()
    if not name:
        raise AppError("invalid_name", "Shelf name cannot be empty", 422)
    existing = (
        db.query(models.Shelf)
        .filter(models.Shelf.owner_id == user.id, models.Shelf.name.ilike(name))
        .first()
    )
    if existing:
        raise AppError("duplicate_shelf", "A shelf with this name already exists", 409)
    shelf = models.Shelf(owner_id=user.id, name=name)
    db.add(shelf)
    db.commit()
    db.refresh(shelf)
    return schemas.ShelfOut(id=shelf.id, name=shelf.name, book_count=0)


@router.get("", response_model=list[schemas.ShelfOut])
def list_shelves(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    shelves = db.query(models.Shelf).filter(models.Shelf.owner_id == user.id).all()
    return [
        schemas.ShelfOut(id=s.id, name=s.name, book_count=len(s.books))
        for s in shelves
    ]


@router.delete("/{shelf_id}", status_code=204)
def delete_shelf(
    shelf_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user),
):
    shelf = owned_shelf_or_404(shelf_id, db, user)
    db.delete(shelf)
    db.commit()
    return None
