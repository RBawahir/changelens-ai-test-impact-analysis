"""Password hashing, JWT issuance/verification, ISBN checksum validation.

Trace: FR-01, FR-02, NFR-01, NFR-05.
"""
import re
from datetime import datetime, timedelta, timezone

import bcrypt
import jwt

from . import config


def hash_password(password: str) -> str:
    return bcrypt.hashpw(password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def verify_password(password: str, password_hash: str) -> bool:
    try:
        return bcrypt.checkpw(password.encode("utf-8"), password_hash.encode("utf-8"))
    except ValueError:
        return False


def create_access_token(user_id: int) -> str:
    now = datetime.now(timezone.utc)
    payload = {
        "sub": str(user_id),
        "iat": now,
        "exp": now + timedelta(minutes=config.JWT_EXPIRE_MINUTES),
    }
    return jwt.encode(payload, config.JWT_SECRET, algorithm=config.JWT_ALGORITHM)


def decode_access_token(token: str) -> int | None:
    try:
        payload = jwt.decode(token, config.JWT_SECRET, algorithms=[config.JWT_ALGORITHM])
        return int(payload["sub"])
    except (jwt.PyJWTError, KeyError, ValueError):
        return None


def validate_password_policy(password: str) -> bool:
    if len(password) < config.PASSWORD_MIN_LENGTH:
        return False
    return bool(re.search(r"[A-Za-z]", password)) and bool(re.search(r"\d", password))


def _isbn10_checksum_valid(isbn: str) -> bool:
    digits = isbn.replace("-", "")
    if len(digits) != 10 or not re.match(r"^\d{9}[\dX]$", digits):
        return False
    total = 0
    for i, ch in enumerate(digits):
        value = 10 if ch == "X" else int(ch)
        total += (10 - i) * value
    return total % 11 == 0


def _isbn13_checksum_valid(isbn: str) -> bool:
    digits = isbn.replace("-", "")
    if len(digits) != 13 or not digits.isdigit():
        return False
    total = sum((1 if i % 2 == 0 else 3) * int(d) for i, d in enumerate(digits))
    return total % 10 == 0


def validate_isbn(isbn: str | None) -> bool:
    """None/empty is allowed (ISBN optional at the service layer is NOT the
    case per FR-03 -- callers must require it where the FR says so). This
    function only validates checksum correctness of a supplied value."""
    if not isbn:
        return False
    cleaned = isbn.replace("-", "").replace(" ", "")
    if len(cleaned) == 10:
        return _isbn10_checksum_valid(cleaned)
    if len(cleaned) == 13:
        return _isbn13_checksum_valid(cleaned)
    return False
