"""TC-012..TC-015 -- FR-07, FR-08."""
from datetime import datetime, timezone


def test_valid_transitions(client, new_user_headers, make_book):
    """TC-012 FR-07"""
    book = make_book(new_user_headers, pages=400)
    r1 = client.post(f"/api/books/{book['id']}/status", headers=new_user_headers, json={"status": "reading"})
    assert r1.status_code == 200
    assert r1.json()["current_page"] == 0

    r2 = client.post(f"/api/books/{book['id']}/status", headers=new_user_headers, json={"status": "finished"})
    assert r2.status_code == 200
    assert r2.json()["finished_at"] is not None
    finished_at = datetime.fromisoformat(r2.json()["finished_at"])
    assert finished_at.tzinfo is not None, "finished_at must be an unambiguous UTC timestamp (NFR-05)"
    assert abs((datetime.now(timezone.utc) - finished_at).total_seconds()) < 30

    book2 = make_book(new_user_headers, title="Abandon me")
    client.post(f"/api/books/{book2['id']}/status", headers=new_user_headers, json={"status": "reading"})
    r3 = client.post(f"/api/books/{book2['id']}/status", headers=new_user_headers, json={"status": "abandoned"})
    assert r3.status_code == 200
    assert r3.json()["finished_at"] is not None


def test_invalid_transitions_rejected(client, new_user_headers, make_book):
    """TC-013 FR-07"""
    book = make_book(new_user_headers)
    r = client.post(f"/api/books/{book['id']}/status", headers=new_user_headers, json={"status": "finished"})
    assert r.status_code == 422
    assert r.json()["code"] == "invalid_transition"

    client.post(f"/api/books/{book['id']}/status", headers=new_user_headers, json={"status": "reading"})
    client.post(f"/api/books/{book['id']}/status", headers=new_user_headers, json={"status": "finished"})
    r2 = client.post(f"/api/books/{book['id']}/status", headers=new_user_headers, json={"status": "reading"})
    assert r2.status_code == 422
    assert r2.json()["code"] == "invalid_transition"


def test_progress_update_computes_percent(client, new_user_headers, make_book):
    """TC-014 FR-08"""
    book = make_book(new_user_headers, pages=412)
    client.post(f"/api/books/{book['id']}/status", headers=new_user_headers, json={"status": "reading"})
    r = client.post(f"/api/books/{book['id']}/progress", headers=new_user_headers, json={"current_page": 206})
    assert r.status_code == 200
    assert r.json()["percent_complete"] == 50


def test_progress_rejected_when_not_reading(client, new_user_headers, make_book):
    """TC-015 FR-08"""
    book = make_book(new_user_headers)
    r = client.post(f"/api/books/{book['id']}/progress", headers=new_user_headers, json={"current_page": 10})
    assert r.status_code == 422
    assert r.json()["code"] == "invalid_state"
