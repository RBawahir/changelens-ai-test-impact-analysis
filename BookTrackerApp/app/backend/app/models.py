"""SQLAlchemy models. Trace: PRD §7 Data Model, FR-01..FR-18."""
import enum
from datetime import datetime, timezone

from sqlalchemy import (
    Column, Integer, String, Float, Boolean, ForeignKey, DateTime, Enum,
    UniqueConstraint, Text,
)
from sqlalchemy.orm import relationship

from .database import Base


def utcnow():
    return datetime.now(timezone.utc)


class ReadingStatus(str, enum.Enum):
    want_to_read = "want_to_read"
    reading = "reading"
    finished = "finished"
    abandoned = "abandoned"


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

    rating = Column(Integer, nullable=True)
    review = Column(Text, nullable=True)

    finished_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow)

    owner = relationship("User", back_populates="books")
    shelves = relationship("BookShelf", back_populates="book", cascade="all, delete-orphan")
    tags = relationship("Tag", back_populates="book", cascade="all, delete-orphan")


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
