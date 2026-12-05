"""TC-019..TC-023 -- FR-11, FR-12, FR-13."""


def test_create_shelf(client, new_user_headers):
    """TC-019 FR-11"""
    r = client.post("/api/shelves", headers=new_user_headers, json={"name": "Favorites"})
    assert r.status_code == 201
    assert r.json()["book_count"] == 0


def test_duplicate_shelf_case_insensitive(client, new_user_headers):
    """TC-020 FR-11"""
    client.post("/api/shelves", headers=new_user_headers, json={"name": "Favorites"})
    r = client.post("/api/shelves", headers=new_user_headers, json={"name": "favorites"})
    assert r.status_code == 409
    assert r.json()["code"] == "duplicate_shelf"


def test_delete_shelf_keeps_books(client, new_user_headers, make_book):
    """TC-021 FR-11"""
    shelf = client.post("/api/shelves", headers=new_user_headers, json={"name": "Temp"}).json()
    book = make_book(new_user_headers)
    client.post(f"/api/books/{book['id']}/shelves/{shelf['id']}", headers=new_user_headers)

    r = client.delete(f"/api/shelves/{shelf['id']}", headers=new_user_headers)
    assert r.status_code == 204

    shelves = client.get("/api/shelves", headers=new_user_headers).json()
    assert shelf["id"] not in [s["id"] for s in shelves]
    book_after = client.get(f"/api/books/{book['id']}", headers=new_user_headers)
    assert book_after.status_code == 200


def test_add_remove_shelf_idempotent(client, new_user_headers, make_book):
    """TC-022 FR-12"""
    shelf = client.post("/api/shelves", headers=new_user_headers, json={"name": "Tech"}).json()
    book = make_book(new_user_headers)

    r1 = client.post(f"/api/books/{book['id']}/shelves/{shelf['id']}", headers=new_user_headers)
    r2 = client.post(f"/api/books/{book['id']}/shelves/{shelf['id']}", headers=new_user_headers)
    assert r1.status_code == 200 and r2.status_code == 200
    assert r2.json()["shelf_ids"].count(shelf["id"]) == 1

    r3 = client.delete(f"/api/books/{book['id']}/shelves/{shelf['id']}", headers=new_user_headers)
    assert shelf["id"] not in r3.json()["shelf_ids"]


def test_tags_dedup_and_max_limit(client, new_user_headers, make_book):
    """TC-023 FR-13"""
    book = make_book(new_user_headers)
    r = client.put(f"/api/books/{book['id']}/tags", headers=new_user_headers,
                    json={"tags": ["sci-fi", "Sci-Fi", "classic"]})
    assert r.status_code == 200
    assert len(r.json()["tags"]) == 2

    too_many = [f"tag{i}" for i in range(11)]
    r2 = client.put(f"/api/books/{book['id']}/tags", headers=new_user_headers, json={"tags": too_many})
    assert r2.status_code == 422
    assert r2.json()["code"] == "too_many_tags"
