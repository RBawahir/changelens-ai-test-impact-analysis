"""FR-17: yearly reading goal."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db
from ..deps import get_current_user

router = APIRouter(prefix="/api/goals", tags=["goals"])


@router.put("", response_model=schemas.GoalProgressOut)
def set_goal(
    payload: schemas.GoalCreate,
    db: Session = Depends(get_db), user: models.User = Depends(get_current_user),
):
    goal = (
        db.query(models.ReadingGoal)
        .filter(models.ReadingGoal.owner_id == user.id, models.ReadingGoal.year == payload.year)
        .first()
    )
    if goal:
        goal.target_books = payload.target_books
    else:
        goal = models.ReadingGoal(owner_id=user.id, year=payload.year, target_books=payload.target_books)
        db.add(goal)
    db.commit()
    db.refresh(goal)
    return _progress(db, user, payload.year, goal)


@router.get("/{year}", response_model=schemas.GoalProgressOut)
def get_goal_progress(
    year: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user),
):
    goal = (
        db.query(models.ReadingGoal)
        .filter(models.ReadingGoal.owner_id == user.id, models.ReadingGoal.year == year)
        .first()
    )
    return _progress(db, user, year, goal)


def _progress(db, user, year, goal):
    books_read = (
        db.query(models.Book)
        .filter(
            models.Book.owner_id == user.id,
            models.Book.status == models.ReadingStatus.finished,
            models.Book.archived_at.is_(None),  # CR-001 AMB-04
        )
        .all()
    )
    count = sum(1 for b in books_read if b.finished_at and b.finished_at.year == year)
    if goal is None:
        return schemas.GoalProgressOut(year=year, goal_set=False, books_read=count)
    percent = min(100, round(100 * count / goal.target_books)) if goal.target_books else None
    return schemas.GoalProgressOut(
        year=year, goal_set=True, target_books=goal.target_books,
        books_read=count, percent_complete=percent,
    )
