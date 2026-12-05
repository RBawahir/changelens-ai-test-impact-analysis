"""TC-039..TC-041 -- FR-03, FR-04, FR-05."""
from conftest import BASE_URL


def test_add_book_flow(page, login_as):
    """TC-039 FR-03"""
    login_as("priya@example.com", "readMore26")
    page.get_by_test_id("nav-add-book").click()
    page.wait_for_selector('[data-testid="book-form-page"]')
    page.get_by_test_id("book-title-input").fill("The Pragmatic Programmer")
    page.get_by_test_id("book-author-input").fill("Andrew Hunt")
    page.get_by_test_id("book-isbn-input").fill("9780135957059")
    page.get_by_test_id("book-form-submit").click()
    page.wait_for_selector('[data-testid="book-detail-page"]')
    assert page.get_by_test_id("book-detail-title").inner_text() == "The Pragmatic Programmer"


def test_edit_book_flow(page, login_as):
    """TC-040 FR-04"""
    login_as("priya@example.com", "readMore26")
    page.wait_for_selector('[data-testid="book-row-1"]')
    page.get_by_test_id("book-link-1").click()
    page.wait_for_selector('[data-testid="book-detail-page"]')
    page.get_by_test_id("edit-book-link").click()
    page.wait_for_selector('[data-testid="book-form-page"]')
    page.get_by_test_id("book-title-input").fill("Dune (Annotated)")
    page.get_by_test_id("book-form-submit").click()
    page.wait_for_selector('[data-testid="book-detail-page"]')
    assert page.get_by_test_id("book-detail-title").inner_text() == "Dune (Annotated)"


def test_delete_book_flow(page, login_as):
    """TC-041 FR-05"""
    login_as("priya@example.com", "readMore26")
    page.wait_for_selector('[data-testid="book-row-1"]')
    page.get_by_test_id("book-link-1").click()
    page.wait_for_selector('[data-testid="book-detail-page"]')
    page.get_by_test_id("delete-book-button").click()
    page.wait_for_selector('[data-testid="library-page"]')
    assert page.locator('[data-testid="book-row-1"]').count() == 0
