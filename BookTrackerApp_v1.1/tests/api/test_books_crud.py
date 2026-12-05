"""TC-006..TC-011 -- FR-03..FR-06."""


def test_add_book_valid_isbn(client, new_user_headers):
    """TC-006 FR-03"""
    r10 = client.post("/api/books", headers=new_user_headers, json={
        "title": "Clean Code", "author": "Robert C. Martin", "isbn": "0132350882",
    })
    assert r10.status_code == 201, r10.text
    assert r10.json()["status"] == "want_to_read"

    r13 = client.post("/api/books", headers=new_user_headers, json={
        "title": "Dune", "author": "Frank Herbert", "isbn": "9780441013593",
    })
    assert r13.status_code == 201, r13.text


def test_add_book_invalid_isbn(client, new_user_headers):
    """TC-007 FR-03"""
    r = client.post("/api/books", headers=new_user_headers, json={
        "title": "Bad Book", "author": "X", "isbn": "1234567890",
    })
    assert r.status_code == 422
    assert r.json()["code"] == "invalid_isbn"


def test_edit_book(client, new_user_headers, make_book):
    """TC-008 FR-04"""
    book = make_book(new_user_headers, title="Original Title")
    r = client.patch(f"/api/books/{book['id']}", headers=new_user_headers, json={"title": "Updated Title", "genre": "Updated Genre"})
    assert r.status_code == 200
    assert r.json()["title"] == "Updated Title"
    assert r.json()["genre"] == "Updated Genre"


def test_delete_own_book(client, new_user_headers, make_book):
    """TC-009 FR-05"""
    book = make_book(new_user_headers)
    r = client.delete(f"/api/books/{book['id']}", headers=new_user_headers)
    assert r.status_code == 204
    r2 = client.get(f"/api/books/{book['id']}", headers=new_user_headers)
    assert r2.status_code == 404


def test_cross_user_access_404(client, priya_headers, new_user_headers):
    """TC-010 FR-05, NFR-01"""
    books = client.get("/api/books", headers=priya_headers).json()["items"]
    priya_book_id = books[0]["id"]

    r_get = client.get(f"/api/books/{priya_book_id}", headers=new_user_headers)
    assert r_get.status_code == 404
    r_del = client.delete(f"/api/books/{priya_book_id}", headers=new_user_headers)
    assert r_del.status_code == 404


def test_list_and_detail_scoped_to_owner(client, priya_headers, sam_headers):
    """TC-011 FR-06"""
    priya_books = client.get("/api/books", headers=priya_headers).json()
    sam_books = client.get("/api/books", headers=sam_headers).json()
    assert priya_books["total_count"] == 5
    assert sam_books["total_count"] == 1
