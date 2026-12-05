"""TC-042, TC-048, TC-049, TC-050 -- FR-06, FR-14, FR-15, FR-16."""
import httpx

from conftest import API_URL


def test_library_lists_seeded_books(page, login_as):
    """TC-042 FR-06"""
    login_as("priya@example.com", "readMore26")
    page.wait_for_selector('[data-testid="book-row-1"]')
    rows = page.locator('[data-testid="book-list"] li')
    assert rows.count() == 5
    assert page.locator('[data-testid="book-status-1"]').inner_text() == "finished"


def test_search_filters_live(page, login_as):
    """TC-048 FR-14"""
    login_as("priya@example.com", "readMore26")
    page.wait_for_selector('[data-testid="book-row-1"]')
    page.get_by_test_id("search-input").fill("Dune")
    page.wait_for_timeout(400)
    rows = page.locator('[data-testid="book-list"] li')
    assert rows.count() == 1
    assert "Dune" in page.locator('[data-testid="book-list"]').inner_text()


def test_filter_and_sort_controls(page, login_as):
    """TC-049 FR-15, FR-16"""
    login_as("priya@example.com", "readMore26")
    page.wait_for_selector('[data-testid="book-row-1"]')
    page.get_by_test_id("filter-status").select_option("finished")
    page.wait_for_timeout(400)
    assert page.locator('[data-testid="book-list"] li').count() == 2

    page.get_by_test_id("filter-status").select_option("")
    page.get_by_test_id("sort-select").select_option("title")
    page.wait_for_timeout(400)
    assert page.locator('[data-testid="book-list"] li').count() == 5


def _valid_isbn13(seq: int) -> str:
    prefix = f"978{seq:09d}"
    total = sum((1 if i % 2 == 0 else 3) * int(d) for i, d in enumerate(prefix))
    check = (10 - (total % 10)) % 10
    return prefix + str(check)


def test_pagination_controls(page, login_as):
    """TC-050 FR-16"""
    login_as("priya@example.com", "readMore26")
    # Seed enough extra books via the API so there is a second page to
    # paginate to (page_size is fixed at 20 in the Library UI; priya starts
    # with 5 seeded books).
    token = page.evaluate("() => localStorage.getItem('bt_token')")
    headers = {"Authorization": f"Bearer {token}"}
    created = 0
    for i in range(20):
        r = httpx.post(f"{API_URL}/api/books", headers=headers, json={
            "title": f"Pagination Filler {i}", "author": "Filler Author", "isbn": _valid_isbn13(100 + i),
        })
        assert r.status_code == 201, r.text
        created += 1
    assert created == 20
    page.reload()
    page.wait_for_selector('[data-testid="page-info"]')
    info_before = page.get_by_test_id("page-info").inner_text()
    assert "Page 1" in info_before
    page.get_by_test_id("page-next").click()
    page.wait_for_timeout(400)
    info_after = page.get_by_test_id("page-info").inner_text()
    assert "Page 2" in info_after
    page.get_by_test_id("page-prev").click()
    page.wait_for_timeout(400)
    assert "Page 1" in page.get_by_test_id("page-info").inner_text()
