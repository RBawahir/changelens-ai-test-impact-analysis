"""FR-01 (registration), FR-02 (login)."""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from .. import models, schemas
from ..database import get_db
from ..errors import AppError
from ..security import hash_password, verify_password, create_access_token, validate_password_policy

router = APIRouter(prefix="/api/auth", tags=["auth"])


@router.post("/register", response_model=schemas.TokenResponse, status_code=201)
def register(payload: schemas.RegisterRequest, db: Session = Depends(get_db)):
    if not validate_password_policy(payload.password):
        raise AppError(
            "weak_password",
            "Password must be at least 8 characters and include a letter and a number",
            422,
        )
    existing = db.query(models.User).filter(models.User.email == payload.email).first()
    if existing:
        raise AppError("email_taken", "An account with this email already exists", 409)
    user = models.User(email=payload.email, password_hash=hash_password(payload.password))
    db.add(user)
    db.commit()
    db.refresh(user)
    return schemas.TokenResponse(access_token=create_access_token(user.id))


@router.post("/login", response_model=schemas.TokenResponse)
def login(payload: schemas.LoginRequest, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == payload.email).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise AppError("invalid_credentials", "Incorrect email or password", 401)
    return schemas.TokenResponse(access_token=create_access_token(user.id))
