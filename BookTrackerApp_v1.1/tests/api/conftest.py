import os
import sys
import pathlib

BACKEND_DIR = pathlib.Path(__file__).resolve().parents[2] / "app" / "backend"
sys.path.insert(0, str(BACKEND_DIR))

TEST_DB = pathlib.Path(__file__).resolve().parent / "test_books_tracker.db"
os.environ.setdefault("JWT_SECRET", "test-secret-not-for-prod-but-at-least-32-bytes-long")
os.environ["DATABASE_URL"] = f"sqlite:///{TEST_DB}"
os.environ.setdefault("ENV", "development")

import pytest
from fastapi.testclient import TestClient

from app.main import app  # noqa: E402
from app.database import init_db  # noqa: E402

init_db()


@pytest.fixture()
def client():
    c = TestClient(app)
    r = c.post("/api/dev/reset-seed")
    assert r.status_code == 200, r.text
    return c


def _login(client, email, password):
    r = client.post("/api/auth/login", json={"email": email, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture()
def priya_headers(client):
    return _login(client, "priya@example.com", "readMore26")


@pytest.fixture()
def sam_headers(client):
    return _login(client, "sam@example.com", "casualRead1")


@pytest.fixture()
def new_user_headers(client):
    r = client.post("/api/auth/register", json={"email": "fixture-user@example.com", "password": "goodPass1"})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture()
def make_book(client):
    def _make(headers, **overrides):
        payload = {
            "title": "Fixture Book", "author": "Fixture Author", "isbn": "9780132350884",
            "genre": "Software", "pages": 400, "published_year": 2020,
        }
        payload.update(overrides)
        r = client.post("/api/books", headers=headers, json=payload)
        assert r.status_code == 201, r.text
        return r.json()
    return _make
