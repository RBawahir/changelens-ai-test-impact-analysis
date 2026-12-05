from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base

from . import config

connect_args = {"check_same_thread": False} if config.DATABASE_URL.startswith("sqlite") else {}
engine = create_engine(config.DATABASE_URL, connect_args=connect_args)
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)
Base = declarative_base()


def get_db():
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db():
    from . import models  # noqa: F401  (register every table, including CR-001's loans, before create_all)
    Base.metadata.create_all(bind=engine)
    migrate_v10_to_v11()


def migrate_v10_to_v11():
    """CR-001 data migration for an existing v1.0 database (idempotent):
    - add books.archived_at if missing;
    - rename stored status 'abandoned' to 'did_not_finish';
    - integer ratings keep their value (stored as REAL from now on).
    """
    from sqlalchemy import inspect, text

    insp = inspect(engine)
    if "books" not in insp.get_table_names():
        return
    cols = {c["name"] for c in insp.get_columns("books")}
    with engine.begin() as conn:
        if "archived_at" not in cols:
            conn.execute(text("ALTER TABLE books ADD COLUMN archived_at DATETIME"))
        conn.execute(text("UPDATE books SET status = 'did_not_finish' WHERE status IN ('abandoned', 'ABANDONED')"))
        conn.execute(text("UPDATE books SET rating = rating * 1.0 WHERE rating IS NOT NULL"))
