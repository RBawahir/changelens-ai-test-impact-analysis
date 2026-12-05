"""NFR-04: seed/reset endpoint for deterministic test fixtures.
Disabled whenever ENV=production, per NFR-01.
"""
from datetime import datetime, timezone

from fastapi import APIRouter
from sqlalchemy import text

from .. import config, models
from ..database import SessionLocal, Base, engine
from ..errors import AppError
from ..security import hash_password

router = APIRouter(prefix="/api/dev", tags=["dev"])

SEED_USERS = [
    {"email": "priya@example.com", "password": "readMore26"},
    {"email": "sam@example.com", "password": "casualRead1"},
]


@router.post("/reset-seed", status_code=200)
def reset_seed():
    if config.IS_PRODUCTION:
        raise AppError("forbidden_in_production", "Seed/reset is disabled in production", 403)

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        priya = models.User(email=SEED_USERS[0]["email"], password_hash=hash_password(SEED_USERS[0]["password"]))
        sam = models.User(email=SEED_USERS[1]["email"], password_hash=hash_password(SEED_USERS[1]["password"]))
        db.add_all([priya, sam])
        db.flush()

        now_year = datetime.now(timezone.utc).year

        fiction_shelf = models.Shelf(owner_id=priya.id, name="Favorites")
        challenge_shelf = models.Shelf(owner_id=priya.id, name=f"{now_year} Challenge")
        db.add_all([fiction_shelf, challenge_shelf])
        db.flush()

        books = [
            models.Book(
                owner_id=priya.id, title="Dune", author="Frank Herbert", isbn="9780441013593",
                genre="Science Fiction", pages=412, published_year=1965,
                status=models.ReadingStatus.finished, rating=5, review="A classic.",
                finished_at=datetime(now_year, 2, 10, tzinfo=timezone.utc),
            ),
            models.Book(
                owner_id=priya.id, title="Project Hail Mary", author="Andy Weir", isbn="9780593135204",
                genre="Science Fiction", pages=476, published_year=2021,
                status=models.ReadingStatus.finished, rating=5,
                finished_at=datetime(now_year, 3, 22, tzinfo=timezone.utc),
            ),
            models.Book(
                owner_id=priya.id, title="The Hobbit", author="J.R.R. Tolkien", isbn="9780547928227",
                genre="Fantasy", pages=310, published_year=1937,
                status=models.ReadingStatus.reading, current_page=120, percent_complete=39,
            ),
            models.Book(
                owner_id=priya.id, title="Educated", author="Tara Westover", isbn="9780399590504",
                genre="Memoir", pages=334, published_year=2018,
                status=models.ReadingStatus.want_to_read,
            ),
            models.Book(
                owner_id=priya.id, title="A Brief History of Time", author="Stephen Hawking",
                isbn="9780553380163", genre="Science", pages=256, published_year=1988,
                status=models.ReadingStatus.did_not_finish, rating=2,
                finished_at=datetime(now_year, 1, 5, tzinfo=timezone.utc),
            ),
        ]
        db.add_all(books)
        db.flush()

        db.add(models.Tag(book_id=books[0].id, label="sci-fi"))
        db.add(models.Tag(book_id=books[0].id, label="favorite"))
        db.add(models.BookShelf(book_id=books[0].id, shelf_id=fiction_shelf.id))
        db.add(models.BookShelf(book_id=books[1].id, shelf_id=fiction_shelf.id))
        db.add(models.BookShelf(book_id=books[1].id, shelf_id=challenge_shelf.id))

        db.add(models.ReadingGoal(owner_id=priya.id, year=now_year, target_books=24))

        sam_book = models.Book(
            owner_id=sam.id, title="Atomic Habits", author="James Clear", isbn="9780735211292",
            genre="Self-help", pages=320, published_year=2018,
            status=models.ReadingStatus.want_to_read,
        )
        db.add(sam_book)

        db.commit()
    finally:
        db.close()

    return {"status": "seeded", "users": [u["email"] for u in SEED_USERS]}
