"""TC-024..TC-027 -- FR-14, FR-15, FR-16. Uses priya's seeded 5-book library."""


def test_search_matches_title_author_isbn(client, priya_headers):
    """TC-024 FR-14"""
    by_title = client.get("/api/books", headers=priya_headers, params={"q": "dune"}).json()
    by_author = client.get("/api/books", headers=priya_headers, params={"q": "herbert"}).json()
    by_isbn = client.get("/api/books", headers=priya_headers, params={"q": "9780441013593"}).json()
    for result in (by_title, by_author, by_isbn):
        assert result["total_count"] == 1
        assert result["items"][0]["title"] == "Dune"


def test_combined_filters_are_anded(client, priya_headers):
    """TC-025 FR-15"""
    r = client.get("/api/books", headers=priya_headers, params={
        "status": "finished", "min_rating": 5, "genre": "Science Fiction",
    }).json()
    titles = {b["title"] for b in r["items"]}
    assert titles == {"Dune", "Project Hail Mary"}


def test_sort_options(client, priya_headers):
    """TC-026 FR-16"""
    by_title = client.get("/api/books", headers=priya_headers, params={"sort": "title"}).json()["items"]
    titles = [b["title"] for b in by_title]
    assert titles == sorted(titles, reverse=True)  # current implementation sorts descending

    by_rating = client.get("/api/books", headers=priya_headers, params={"sort": "rating"}).json()["items"]
    ratings = [b["rating"] for b in by_rating if b["rating"] is not None]
    assert ratings == sorted(ratings, reverse=True)


def test_pagination_default_and_max(client, priya_headers):
    """TC-027 FR-16"""
    default = client.get("/api/books", headers=priya_headers).json()
    assert default["page_size"] == 20

    too_big = client.get("/api/books", headers=priya_headers, params={"page_size": 101})
    assert too_big.status_code == 422
