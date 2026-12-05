"""FR-11: shelf management."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import config, models, schemas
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
    if name.lower() == config.LENT_OUT_SHELF_NAME.lower():  # CR-001 AMB-08: reserved
        raise AppError("duplicate_shelf", f"'{config.LENT_OUT_SHELF_NAME}' is a built-in shelf", 409)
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
    # CR-001 AMB-04: archived books are not counted on shelves.
    return [
        schemas.ShelfOut(id=s.id, name=s.name, book_count=sum(1 for bs in s.books if bs.book.archived_at is None))
        for s in shelves
    ]


@router.get("/lent-out", response_model=list[schemas.BookOut])
def lent_out_shelf(db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    """CR-001 CHG-10 (proposed FR-23): automatic, read-only shelf of books with an open loan."""
    from .books import _serialize
    books = (db.query(models.Book).join(models.Loan)
             .filter(models.Book.owner_id == user.id, models.Book.archived_at.is_(None), models.Loan.returned_on.is_(None))
             .distinct().all())
    return [_serialize(b) for b in books]


@router.delete("/{shelf_id}", status_code=204)
def delete_shelf(
    shelf_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user),
):
    shelf = owned_shelf_or_404(shelf_id, db, user)
    db.delete(shelf)
    db.commit()
    return None
