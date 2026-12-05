"""TC-031..TC-036 -- NFR-01, NFR-03, NFR-04, NFR-05, NFR-06."""


def test_missing_or_invalid_jwt_rejected(client):
    """TC-031 NFR-01"""
    r1 = client.get("/api/books")
    assert r1.status_code == 401

    r2 = client.get("/api/books", headers={"Authorization": "Bearer not-a-real-token"})
    assert r2.status_code == 401


def test_cross_user_never_403(client, priya_headers, new_user_headers, make_book):
    """TC-032 NFR-01"""
    priya_shelf = client.post("/api/shelves", headers=priya_headers, json={"name": "Private Shelf"}).json()
    other_book = make_book(new_user_headers)

    r = client.post(f"/api/books/{other_book['id']}/shelves/{priya_shelf['id']}", headers=new_user_headers)
    assert r.status_code == 404  # shelf not owned by caller
    assert r.status_code != 403


def test_error_json_shape_consistent(client, new_user_headers):
    """TC-033 NFR-03"""
    responses = [
        client.post("/api/auth/login", json={"email": "nobody@example.com", "password": "x"}),  # 401
        client.get("/api/books/999999", headers=new_user_headers),  # 404
        client.post("/api/shelves", headers=new_user_headers, json={"name": "Dup"}),
        client.post("/api/shelves", headers=new_user_headers, json={"name": "Dup"}),  # 409
        client.post("/api/books", headers=new_user_headers, json={"title": "x", "author": "y", "isbn": "bad"}),  # 422
    ]
    status_codes = {r.status_code for r in responses}
    assert {401, 404, 409, 422} <= status_codes
    for r in responses:
        if r.status_code >= 400:
            body = r.json()
            assert set(body.keys()) == {"code", "message", "details"}, body


def test_isbn_checksum_boundaries(client, new_user_headers):
    """TC-034 NFR-05"""
    valid_x = client.post("/api/books", headers=new_user_headers, json={
        "title": "ISBN-10 X check digit", "author": "A", "isbn": "080442957X",
    })
    assert valid_x.status_code == 201, valid_x.text

    bad_isbn10 = client.post("/api/books", headers=new_user_headers, json={
        "title": "Bad ISBN-10", "author": "A", "isbn": "0132350883",
    })
    assert bad_isbn10.status_code == 422

    bad_isbn13 = client.post("/api/books", headers=new_user_headers, json={
        "title": "Bad ISBN-13", "author": "A", "isbn": "9780441013590",
    })
    assert bad_isbn13.status_code == 422


def test_health_requires_no_auth(client):
    """TC-035 NFR-06"""
    r = client.get("/health")
    assert r.status_code == 200
    assert r.json()["status"] == "ok"


def test_seed_reset_produces_fixed_dataset(client):
    """TC-036 NFR-04"""
    priya = client.post("/api/auth/login", json={"email": "priya@example.com", "password": "readMore26"})
    sam = client.post("/api/auth/login", json={"email": "sam@example.com", "password": "casualRead1"})
    assert priya.status_code == 200 and sam.status_code == 200

    priya_headers = {"Authorization": f"Bearer {priya.json()['access_token']}"}
    sam_headers = {"Authorization": f"Bearer {sam.json()['access_token']}"}
    assert client.get("/api/books", headers=priya_headers).json()["total_count"] == 5
    assert client.get("/api/books", headers=sam_headers).json()["total_count"] == 1
