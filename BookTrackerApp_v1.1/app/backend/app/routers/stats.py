"""FR-18: stats dashboard."""
from datetime import datetime, timezone

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db
from ..deps import get_current_user

router = APIRouter(prefix="/api/stats", tags=["stats"])


@router.get("", response_model=schemas.StatsOut)
def get_stats(
    year: int = Query(default_factory=lambda: datetime.now(timezone.utc).year),
    db: Session = Depends(get_db), user: models.User = Depends(get_current_user),
):
    # CR-001 AMB-04: archived books are excluded from the dashboard.
    all_books = db.query(models.Book).filter(models.Book.owner_id == user.id, models.Book.archived_at.is_(None)).all()
    finished_this_year = [
        b for b in all_books
        if b.status == models.ReadingStatus.finished and b.finished_at and b.finished_at.year == year
    ]
    pages_read = sum(b.pages or 0 for b in finished_this_year)
    ratings = [b.rating for b in finished_this_year if b.rating is not None]
    avg_rating = round(sum(ratings) / len(ratings), 2) if ratings else None

    breakdown: dict[str, int] = {}
    for b in all_books:
        breakdown[b.status.value] = breakdown.get(b.status.value, 0) + 1

    return schemas.StatsOut(
        year=year, books_finished=len(finished_this_year), pages_read=pages_read,
        average_rating=avg_rating, status_breakdown=breakdown,
    )
