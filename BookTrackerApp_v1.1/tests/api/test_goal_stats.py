"""TC-028..TC-030 -- FR-17, FR-18. Uses priya's seeded library (2 finished this year)."""
from datetime import datetime, timezone

THIS_YEAR = datetime.now(timezone.utc).year


def test_set_goal_and_progress(client, priya_headers):
    """TC-028 FR-17"""
    r = client.put("/api/goals", headers=priya_headers, json={"year": THIS_YEAR, "target_books": 10})
    assert r.status_code == 200
    assert r.json()["target_books"] == 10
    assert r.json()["books_read"] == 2
    assert r.json()["percent_complete"] == 20

    r2 = client.put("/api/goals", headers=priya_headers, json={"year": THIS_YEAR, "target_books": 20})
    assert r2.status_code == 200
    assert r2.json()["target_books"] == 20  # upsert, not a duplicate


def test_goal_not_set_is_not_an_error(client, new_user_headers):
    """TC-029 FR-17"""
    r = client.get("/api/goals/2099", headers=new_user_headers)
    assert r.status_code == 200
    assert r.json()["goal_set"] is False


def test_stats_dashboard_totals(client, priya_headers):
    """TC-030 FR-18"""
    r = client.get("/api/stats", headers=priya_headers, params={"year": THIS_YEAR})
    assert r.status_code == 200
    data = r.json()
    assert data["books_finished"] == 2
    assert data["pages_read"] == 412 + 476  # Dune + Project Hail Mary
    assert data["average_rating"] == 5.0
    assert data["status_breakdown"] == {
        "finished": 2, "reading": 1, "want_to_read": 1, "abandoned": 1,
    }
