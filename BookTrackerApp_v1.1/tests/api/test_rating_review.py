"""TC-016..TC-018 -- FR-09, FR-10."""


def _finish(client, headers, book_id):
    client.post(f"/api/books/{book_id}/status", headers=headers, json={"status": "reading"})
    client.post(f"/api/books/{book_id}/status", headers=headers, json={"status": "finished"})


def test_set_valid_rating(client, new_user_headers, make_book):
    """TC-016 FR-09"""
    book = make_book(new_user_headers)
    _finish(client, new_user_headers, book["id"])
    r = client.post(f"/api/books/{book['id']}/rating", headers=new_user_headers, json={"rating": 5})
    assert r.status_code == 200
    assert r.json()["rating"] == 5


def test_rating_rejected_out_of_range_or_wrong_state(client, new_user_headers, make_book):
    """TC-017 FR-09"""
    finished_book = make_book(new_user_headers, title="Finished Book")
    _finish(client, new_user_headers, finished_book["id"])
    r1 = client.post(f"/api/books/{finished_book['id']}/rating", headers=new_user_headers, json={"rating": 7})
    assert r1.status_code == 422

    unfinished_book = make_book(new_user_headers, title="Unfinished Book")
    r2 = client.post(f"/api/books/{unfinished_book['id']}/rating", headers=new_user_headers, json={"rating": 4})
    assert r2.status_code == 422
    assert r2.json()["code"] == "invalid_state"


def test_review_stored_verbatim(client, new_user_headers, make_book):
    """TC-018 FR-10"""
    book = make_book(new_user_headers)
    _finish(client, new_user_headers, book["id"])
    text = "Loved the pacing. 10/10, would read again!"
    r = client.post(f"/api/books/{book['id']}/rating", headers=new_user_headers, json={"review": text})
    assert r.status_code == 200
    assert r.json()["review"] == text
