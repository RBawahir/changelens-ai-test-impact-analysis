"""Centralized, environment-driven configuration. No secrets hard-coded.

FR/NFR trace: NFR-01 (Security), NFR-04 (Testability).
"""
import os

JWT_SECRET = os.environ.get("JWT_SECRET", "dev-only-secret-change-me")
JWT_ALGORITHM = "HS256"
JWT_EXPIRE_MINUTES = int(os.environ.get("JWT_EXPIRE_MINUTES", "60"))

ENV = os.environ.get("ENV", "development")
IS_PRODUCTION = ENV == "production"

DATABASE_URL = os.environ.get("DATABASE_URL", "sqlite:///./books_tracker.db")

PASSWORD_MIN_LENGTH = 8
MAX_PAGE_SIZE = 100
DEFAULT_PAGE_SIZE = 25  # CR-001 CHG-06 (was 20)
MAX_TAGS_PER_BOOK = 10
MAX_TAG_LENGTH = 30
MAX_SHELF_NAME_LENGTH = 50
MAX_REVIEW_LENGTH = 2000
MAX_GOAL_TARGET = 1000

# CR-001
RATING_MIN = 0.5
RATING_MAX = 5.0
RATING_STEP = 0.5
MAX_BORROWER_NAME_LENGTH = 100
LENT_OUT_SHELF_NAME = "Lent Out"   # automatic, read-only shelf (AMB-08); name reserved
