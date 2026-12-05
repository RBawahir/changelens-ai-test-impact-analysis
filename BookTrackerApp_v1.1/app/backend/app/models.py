"""SQLAlchemy models. Trace: PRD §7 Data Model, FR-01..FR-18."""
import enum
from datetime import datetime, timezone

from sqlalchemy import (
    Column, Integer, String, Float, Boolean, ForeignKey, DateTime, Date, Enum,
    UniqueConstraint, Text,
)
from sqlalchemy.orm import relationship

from .database import Base


def utcnow():
    return datetime.now(timezone.utc)


class ReadingStatus(str, enum.Enum):
    want_to_read = "want_to_read"
    reading = "reading"
    paused = "paused"                  # CR-001 CHG-02
    finished = "finished"
    did_not_finish = "did_not_finish"  # CR-001 CHG-03 (renamed from "abandoned"; data migrated)


class User(Base):
    __tablename__ = "users"
    id = Column(Integer, primary_key=True)
    email = Column(String(255), unique=True, nullable=False, index=True)
    password_hash = Column(String(255), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    books = relationship("Book", back_populates="owner", cascade="all, delete-orphan")
    shelves = relationship("Shelf", back_populates="owner", cascade="all, delete-orphan")
    goals = relationship("ReadingGoal", back_populates="owner", cascade="all, delete-orphan")


class Book(Base):
    __tablename__ = "books"
    id = Column(Integer, primary_key=True)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    title = Column(String(500), nullable=False)
    author = Column(String(300), nullable=False)
    isbn = Column(String(20), nullable=True)
    genre = Column(String(100), nullable=True)
    pages = Column(Integer, nullable=True)
    published_year = Column(Integer, nullable=True)
    cover_url = Column(String(1000), nullable=True)

    status = Column(Enum(ReadingStatus), nullable=False, default=ReadingStatus.want_to_read)
    current_page = Column(Integer, nullable=True)
    percent_complete = Column(Integer, nullable=True)

    rating = Column(Float, nullable=True)  # CR-001 CHG-01: half-stars 0.5-5.0
    review = Column(Text, nullable=True)

    finished_at = Column(DateTime(timezone=True), nullable=True)
    archived_at = Column(DateTime(timezone=True), nullable=True)  # CR-001 CHG-04: delete archives
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    owner = relationship("User", back_populates="books")
    shelves = relationship("BookShelf", back_populates="book", cascade="all, delete-orphan")
    tags = relationship("Tag", back_populates="book", cascade="all, delete-orphan")
    loans = relationship("Loan", back_populates="book", cascade="all, delete-orphan", order_by="Loan.id")

    @property
    def open_loan(self):
        return next((ln for ln in self.loans if ln.returned_on is None), None)


class Loan(Base):
    """CR-001 CHG-07..CHG-10: a book lent to a friend."""
    __tablename__ = "loans"
    id = Column(Integer, primary_key=True)
    book_id = Column(Integer, ForeignKey("books.id"), nullable=False, index=True)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    borrower_name = Column(String(100), nullable=False)
    lent_on = Column(Date, nullable=False)
    due_on = Column(Date, nullable=False)
    returned_on = Column(Date, nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    book = relationship("Book", back_populates="loans")


class Shelf(Base):
    __tablename__ = "shelves"
    id = Column(Integer, primary_key=True)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    name = Column(String(50), nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow)

    __table_args__ = (UniqueConstraint("owner_id", "name", name="uq_shelf_owner_name"),)

    owner = relationship("User", back_populates="shelves")
    books = relationship("BookShelf", back_populates="shelf", cascade="all, delete-orphan")


class BookShelf(Base):
    __tablename__ = "book_shelves"
    book_id = Column(Integer, ForeignKey("books.id"), primary_key=True)
    shelf_id = Column(Integer, ForeignKey("shelves.id"), primary_key=True)

    book = relationship("Book", back_populates="shelves")
    shelf = relationship("Shelf", back_populates="books")


class Tag(Base):
    __tablename__ = "tags"
    id = Column(Integer, primary_key=True)
    book_id = Column(Integer, ForeignKey("books.id"), nullable=False, index=True)
    label = Column(String(30), nullable=False)

    book = relationship("Book", back_populates="tags")


class ReadingGoal(Base):
    __tablename__ = "reading_goals"
    id = Column(Integer, primary_key=True)
    owner_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    year = Column(Integer, nullable=False)
    target_books = Column(Integer, nullable=False)

    __table_args__ = (UniqueConstraint("owner_id", "year", name="uq_goal_owner_year"),)

    owner = relationship("User", back_populates="goals")
