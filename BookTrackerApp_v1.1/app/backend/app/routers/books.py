"""FR-03..FR-10, FR-12..FR-16: book CRUD, status/progress/rating, shelves, tags,
search/filter/sort/pagination."""
import math
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy import or_
from sqlalchemy.orm import Session

from .. import models, schemas, config
from ..database import get_db
from ..deps import get_current_user, owned_book_or_404, owned_shelf_or_404
from ..errors import AppError
from ..security import validate_isbn

router = APIRouter(prefix="/api/books", tags=["books"])

S = models.ReadingStatus
# CR-001 CHG-02/CHG-03 (AMB-02 default): Paused sits between Reading and the terminal states.
VALID_TRANSITIONS = {
    S.want_to_read: {S.reading},
    S.reading: {S.paused, S.finished, S.did_not_finish},
    S.paused: {S.reading, S.did_not_finish},
    S.finished: set(),
    S.did_not_finish: set(),
}
TERMINAL = (S.finished, S.did_not_finish)


def loan_out(loan: models.Loan) -> schemas.LoanOut:
    today = datetime.now(timezone.utc).date()
    return schemas.LoanOut(
        id=loan.id, book_id=loan.book_id, book_title=loan.book.title if loan.book else "",
        borrower_name=loan.borrower_name, lent_on=loan.lent_on, due_on=loan.due_on, returned_on=loan.returned_on,
        overdue=loan.returned_on is None and loan.due_on < today,
    )


def _serialize(book: models.Book) -> schemas.BookOut:
    return schemas.BookOut(
        id=book.id, title=book.title, author=book.author, isbn=book.isbn,
        genre=book.genre, pages=book.pages, published_year=book.published_year,
        cover_url=book.cover_url, status=book.status, current_page=book.current_page,
        percent_complete=book.percent_complete, rating=book.rating, review=book.review,
        finished_at=book.finished_at, created_at=book.created_at, updated_at=book.updated_at,
        archived_at=book.archived_at, current_loan=loan_out(book.open_loan) if book.open_loan else None,
        shelf_ids=[bs.shelf_id for bs in book.shelves],
        tags=[t.label for t in book.tags],
    )


@router.post("", response_model=schemas.BookOut, status_code=201)
def create_book(
    payload: schemas.BookCreate,
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    if not validate_isbn(payload.isbn):
        raise AppError("invalid_isbn", "ISBN failed checksum validation", 422, {"field": "isbn"})
    book = models.Book(
        owner_id=user.id, title=payload.title, author=payload.author, isbn=payload.isbn,
        genre=payload.genre, pages=payload.pages, published_year=payload.published_year,
        cover_url=payload.cover_url, status=models.ReadingStatus.want_to_read,
    )
    db.add(book)
    db.commit()
    db.refresh(book)
    return _serialize(book)


@router.get("", response_model=schemas.PaginatedBooks)
def list_books(
    q: str | None = None,
    status: models.ReadingStatus | None = None,
    genre: str | None = None,
    shelf_id: int | None = None,
    min_rating: float | None = Query(default=None, ge=0.5, le=5.0),
    sort: str = Query(default="date_added"),
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=config.DEFAULT_PAGE_SIZE, ge=1),
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    if page_size > config.MAX_PAGE_SIZE:
        raise AppError("page_size_too_large", f"page_size must be <= {config.MAX_PAGE_SIZE}", 422)
    if min_rating is not None and not schemas.is_half_step(min_rating):
        raise AppError("invalid_rating", "min_rating must be in half-star steps", 422, {"field": "min_rating"})

    # CR-001 CHG-04: archived books never appear in the library or in search.
    query = db.query(models.Book).filter(models.Book.owner_id == user.id, models.Book.archived_at.is_(None))
    if q:
        like = f"%{q.lower()}%"
        query = query.filter(
            or_(
                models.Book.title.ilike(like),
                models.Book.author.ilike(like),
                models.Book.isbn.ilike(like),
            )
        )
    if status:
        query = query.filter(models.Book.status == status)
    if genre:
        query = query.filter(models.Book.genre == genre)
    if shelf_id:
        query = query.join(models.BookShelf).filter(models.BookShelf.shelf_id == shelf_id)
    if min_rating:
        query = query.filter(models.Book.rating >= min_rating)

    sort_map = {
        "title": models.Book.title,
        "author": models.Book.author,
        "date_added": models.Book.created_at,
        "date_finished": models.Book.finished_at,
        "rating": models.Book.rating,
    }
    sort_col = sort_map.get(sort, models.Book.created_at)
    query = query.order_by(sort_col.desc())

    total_count = query.count()
    items = query.offset((page - 1) * page_size).limit(page_size).all()
    total_pages = max(1, math.ceil(total_count / page_size))
    return schemas.PaginatedBooks(
        items=[_serialize(b) for b in items], total_count=total_count,
        page=page, page_size=page_size, total_pages=total_pages,
    )


@router.get("/archive", response_model=schemas.PaginatedBooks)
def list_archived(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=config.DEFAULT_PAGE_SIZE, ge=1, le=config.MAX_PAGE_SIZE),
    db: Session = Depends(get_db),
    user: models.User = Depends(get_current_user),
):
    """CR-001 CHG-05 (proposed FR-19): the caller's archived books."""
    query = (db.query(models.Book)
             .filter(models.Book.owner_id == user.id, models.Book.archived_at.is_not(None))
             .order_by(models.Book.archived_at.desc()))
    total_count = query.count()
    items = query.offset((page - 1) * page_size).limit(page_size).all()
    return schemas.PaginatedBooks(items=[_serialize(b) for b in items], total_count=total_count, page=page,
                                  page_size=page_size, total_pages=max(1, math.ceil(total_count / page_size)))


@router.get("/{book_id}", response_model=schemas.BookOut)
def get_book(book_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    return _serialize(owned_book_or_404(book_id, db, user))


@router.patch("/{book_id}", response_model=schemas.BookOut)
def update_book(
    book_id: int, payload: schemas.BookUpdate,
    db: Session = Depends(get_db), user: models.User = Depends(get_current_user),
):
    book = owned_book_or_404(book_id, db, user)
    data = payload.model_dump(exclude_unset=True)
    if "isbn" in data and not validate_isbn(data["isbn"]):
        raise AppError("invalid_isbn", "ISBN failed checksum validation", 422, {"field": "isbn"})
    for field, value in data.items():
        setattr(book, field, value)
    db.commit()
    db.refresh(book)
    return _serialize(book)


@router.delete("/{book_id}", status_code=204)
def delete_book(book_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    """CR-001 CHG-04: deleting archives the book (restorable); nothing is removed."""
    book = owned_book_or_404(book_id, db, user)
    if book.open_loan:
        raise AppError("book_on_loan", "A lent book cannot be deleted until it is returned", 409)
    book.archived_at = datetime.now(timezone.utc)
    db.commit()
    return None


@router.post("/{book_id}/restore", response_model=schemas.BookOut)
def restore_book(book_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    """CR-001 CHG-05 (proposed FR-19)."""
    book = owned_book_or_404(book_id, db, user, include_archived=True)
    if book.archived_at is None:
        raise AppError("not_archived", "Book is not archived", 404)
    book.archived_at = None
    db.commit()
    db.refresh(book)
    return _serialize(book)


@router.post("/{book_id}/loans", response_model=schemas.LoanOut, status_code=201)
def create_loan(
    book_id: int, payload: schemas.LoanCreate,
    db: Session = Depends(get_db), user: models.User = Depends(get_current_user),
):
    """CR-001 CHG-07 (proposed FR-20). Archived books are not found (AMB-06); one open loan per book (AMB-07)."""
    book = owned_book_or_404(book_id, db, user)
    if book.open_loan:
        raise AppError("already_on_loan", "This book is already lent out", 409)
    loan = models.Loan(book_id=book.id, owner_id=user.id, borrower_name=payload.borrower_name,
                       lent_on=payload.lent_on, due_on=payload.due_on)
    db.add(loan)
    db.commit()
    db.refresh(loan)
    return loan_out(loan)


@router.post("/{book_id}/status", response_model=schemas.BookOut)
def change_status(
    book_id: int, payload: schemas.StatusUpdate,
    db: Session = Depends(get_db), user: models.User = Depends(get_current_user),
):
    book = owned_book_or_404(book_id, db, user)
    allowed = VALID_TRANSITIONS.get(book.status, set())
    if payload.status not in allowed:
        raise AppError(
            "invalid_transition",
            f"Cannot move a book from {book.status.value} to {payload.status.value}",
            422,
        )
    book.status = payload.status
    if payload.status == models.ReadingStatus.reading and book.current_page is None:
        book.current_page = 0
    if payload.status in TERMINAL:
        book.finished_at = datetime.now(timezone.utc)
    db.commit()
    db.refresh(book)
    return _serialize(book)


@router.post("/{book_id}/progress", response_model=schemas.BookOut)
def update_progress(
    book_id: int, payload: schemas.ProgressUpdate,
    db: Session = Depends(get_db), user: models.User = Depends(get_current_user),
):
    book = owned_book_or_404(book_id, db, user)
    if book.status != models.ReadingStatus.reading:
        raise AppError("invalid_state", "Progress can only be set while a book is Reading", 422)
    book.current_page = payload.current_page
    if book.pages:
        book.percent_complete = min(100, round(100 * payload.current_page / book.pages))
    db.commit()
    db.refresh(book)
    return _serialize(book)


@router.post("/{book_id}/rating", response_model=schemas.BookOut)
def set_rating(
    book_id: int, payload: schemas.RatingReviewUpdate,
    db: Session = Depends(get_db), user: models.User = Depends(get_current_user),
):
    book = owned_book_or_404(book_id, db, user)
    if book.status not in TERMINAL:
        raise AppError("invalid_state", "Rating/review requires Finished or Did Not Finish status", 422)
    if payload.rating is not None:
        book.rating = payload.rating
    if payload.review is not None:
        book.review = payload.review
    db.commit()
    db.refresh(book)
    return _serialize(book)


@router.post("/{book_id}/shelves/{shelf_id}", response_model=schemas.BookOut)
def add_to_shelf(
    book_id: int, shelf_id: int,
    db: Session = Depends(get_db), user: models.User = Depends(get_current_user),
):
    book = owned_book_or_404(book_id, db, user)
    owned_shelf_or_404(shelf_id, db, user)
    exists = (
        db.query(models.BookShelf)
        .filter(models.BookShelf.book_id == book_id, models.BookShelf.shelf_id == shelf_id)
        .first()
    )
    if not exists:
        db.add(models.BookShelf(book_id=book_id, shelf_id=shelf_id))
        db.commit()
    db.refresh(book)
    return _serialize(book)


@router.delete("/{book_id}/shelves/{shelf_id}", response_model=schemas.BookOut)
def remove_from_shelf(
    book_id: int, shelf_id: int,
    db: Session = Depends(get_db), user: models.User = Depends(get_current_user),
):
    book = owned_book_or_404(book_id, db, user)
    link = (
        db.query(models.BookShelf)
        .filter(models.BookShelf.book_id == book_id, models.BookShelf.shelf_id == shelf_id)
        .first()
    )
    if link:
        db.delete(link)
        db.commit()
    db.refresh(book)
    return _serialize(book)


@router.put("/{book_id}/tags", response_model=schemas.BookOut)
def set_tags(
    book_id: int, payload: schemas.TagsUpdate,
    db: Session = Depends(get_db), user: models.User = Depends(get_current_user),
):
    book = owned_book_or_404(book_id, db, user)
    cleaned = []
    seen_lower = set()
    for raw in payload.tags:
        label = raw.strip()[: config.MAX_TAG_LENGTH]
        if not label or label.lower() in seen_lower:
            continue
        seen_lower.add(label.lower())
        cleaned.append(label)
    if len(cleaned) > config.MAX_TAGS_PER_BOOK:
        raise AppError("too_many_tags", f"A book may have at most {config.MAX_TAGS_PER_BOOK} tags", 422)

    db.query(models.Tag).filter(models.Tag.book_id == book_id).delete()
    for label in cleaned:
        db.add(models.Tag(book_id=book_id, label=label))
    db.commit()
    db.refresh(book)
    return _serialize(book)
