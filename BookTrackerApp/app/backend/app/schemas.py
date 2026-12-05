"""Pydantic request/response schemas. Trace: FR-01..FR-18."""
from datetime import datetime, timezone
from typing import Optional

from pydantic import BaseModel, EmailStr, Field, ConfigDict, field_serializer

from .models import ReadingStatus


# ---- Auth (FR-01, FR-02) ----
class RegisterRequest(BaseModel):
    email: EmailStr
    password: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


# ---- Books (FR-03..FR-10) ----
class BookCreate(BaseModel):
    title: str
    author: str
    isbn: str
    genre: Optional[str] = None
    pages: Optional[int] = Field(default=None, gt=0)
    published_year: Optional[int] = None
    cover_url: Optional[str] = None


class BookUpdate(BaseModel):
    title: Optional[str] = None
    author: Optional[str] = None
    isbn: Optional[str] = None
    genre: Optional[str] = None
    pages: Optional[int] = Field(default=None, gt=0)
    published_year: Optional[int] = None
    cover_url: Optional[str] = None


class StatusUpdate(BaseModel):
    status: ReadingStatus


class ProgressUpdate(BaseModel):
    current_page: int = Field(ge=0)


class RatingReviewUpdate(BaseModel):
    rating: Optional[int] = Field(default=None, ge=1, le=5)
    review: Optional[str] = Field(default=None, max_length=2000)


class BookOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    title: str
    author: str
    isbn: Optional[str]
    genre: Optional[str]
    pages: Optional[int]
    published_year: Optional[int]
    cover_url: Optional[str]
    status: ReadingStatus
    current_page: Optional[int]
    percent_complete: Optional[int]
    rating: Optional[int]
    review: Optional[str]
    finished_at: Optional[datetime]
    created_at: datetime
    updated_at: datetime
    shelf_ids: list[int] = []
    tags: list[str] = []

    @field_serializer("finished_at", "created_at", "updated_at")
    def _ensure_utc(self, value: Optional[datetime]):
        """SQLite drops tzinfo on round-trip even for DateTime(timezone=True)
        columns; every timestamp in this app is UTC by convention (PRD §9),
        so make that explicit in the wire format instead of emitting an
        ambiguous offset-less ISO string (NFR-05: data integrity)."""
        if value is None:
            return None
        if value.tzinfo is None:
            value = value.replace(tzinfo=timezone.utc)
        return value.isoformat()


class PaginatedBooks(BaseModel):
    items: list[BookOut]
    total_count: int
    page: int
    page_size: int
    total_pages: int


# ---- Shelves (FR-11, FR-12) ----
class ShelfCreate(BaseModel):
    name: str = Field(max_length=50)


class ShelfOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: int
    name: str
    book_count: int = 0


# ---- Tags (FR-13) ----
class TagsUpdate(BaseModel):
    tags: list[str]


# ---- Reading goal (FR-17) ----
class GoalCreate(BaseModel):
    year: int
    target_books: int = Field(gt=0, le=1000)


class GoalProgressOut(BaseModel):
    year: int
    goal_set: bool
    target_books: Optional[int] = None
    books_read: int = 0
    percent_complete: Optional[int] = None


# ---- Stats dashboard (FR-18) ----
class StatsOut(BaseModel):
    year: int
    books_finished: int
    pages_read: int
    average_rating: Optional[float]
    status_breakdown: dict[str, int]
