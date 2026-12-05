"""CR-001 CHG-08/CHG-09 (proposed FR-21, FR-22): loans list, overdue, mark returned."""
from datetime import datetime, timezone
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db
from ..deps import get_current_user
from ..errors import AppError
from .books import loan_out

router = APIRouter(prefix="/api/loans", tags=["loans"])


@router.get("", response_model=list[schemas.LoanOut])
def list_loans(
    status: Literal["all", "open", "returned", "overdue"] = Query(default="all"),
    db: Session = Depends(get_db), user: models.User = Depends(get_current_user),
):
    today = datetime.now(timezone.utc).date()
    query = db.query(models.Loan).filter(models.Loan.owner_id == user.id)
    if status == "open":
        query = query.filter(models.Loan.returned_on.is_(None))
    elif status == "returned":
        query = query.filter(models.Loan.returned_on.is_not(None))
    elif status == "overdue":  # AMB-10: due before today (UTC); due today is not overdue
        query = query.filter(models.Loan.returned_on.is_(None), models.Loan.due_on < today)
    return [loan_out(ln) for ln in query.order_by(models.Loan.due_on).all()]


@router.post("/{loan_id}/return", response_model=schemas.LoanOut)
def return_loan(loan_id: int, db: Session = Depends(get_db), user: models.User = Depends(get_current_user)):
    loan = db.query(models.Loan).filter(models.Loan.id == loan_id, models.Loan.owner_id == user.id).first()
    if loan is None:
        raise AppError("not_found", "Loan not found", 404)
    if loan.returned_on is not None:
        raise AppError("already_returned", "This loan was already returned", 409)
    loan.returned_on = datetime.now(timezone.utc).date()
    db.commit()
    db.refresh(loan)
    return loan_out(loan)
