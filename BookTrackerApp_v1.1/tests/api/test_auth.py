"""TC-001..TC-005 -- FR-01, FR-02."""


def test_register_valid(client):
    """TC-001 FR-01"""
    r = client.post("/api/auth/register", json={"email": "newreader@example.com", "password": "goodPass1"})
    assert r.status_code == 201
    assert r.json()["access_token"]


def test_register_weak_password(client):
    """TC-002 FR-01"""
    r = client.post("/api/auth/register", json={"email": "weak@example.com", "password": "short"})
    assert r.status_code == 422
    assert r.json()["code"] == "weak_password"


def test_register_duplicate_email(client):
    """TC-003 FR-01"""
    client.post("/api/auth/register", json={"email": "dup@example.com", "password": "goodPass1"})
    r = client.post("/api/auth/register", json={"email": "dup@example.com", "password": "goodPass1"})
    assert r.status_code == 409
    assert r.json()["code"] == "email_taken"


def test_login_valid(client):
    """TC-004 FR-02"""
    r = client.post("/api/auth/login", json={"email": "priya@example.com", "password": "readMore26"})
    assert r.status_code == 200
    assert r.json()["access_token"]


def test_login_invalid_password(client):
    """TC-005 FR-02"""
    r = client.post("/api/auth/login", json={"email": "priya@example.com", "password": "wrong"})
    assert r.status_code == 401
    assert r.json()["code"] == "invalid_credentials"
