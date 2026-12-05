"""TC-046, TC-047 -- FR-11, FR-12, FR-13."""
from playwright.sync_api import expect


def test_create_and_toggle_shelf(page, login_as):
    """TC-046 FR-11, FR-12"""
    login_as("priya@example.com", "readMore26")
    page.get_by_test_id("nav-shelves").click()
    page.wait_for_selector('[data-testid="shelves-page"]')
    page.get_by_test_id("new-shelf-input").fill("Book Club")
    page.get_by_test_id("create-shelf-button").click()
    page.wait_for_timeout(300)
    assert "Book Club" in page.get_by_test_id("shelf-list").inner_text()

    page.get_by_test_id("nav-library").click()
    page.wait_for_selector('[data-testid="book-row-4"]')
    page.get_by_test_id("book-link-4").click()
    page.wait_for_selector('[data-testid="shelves-section"]')
    # A controlled checkbox whose checked state round-trips through an async
    # API call before React re-renders it: .check()'s built-in post-click
    # assertion fires before that round trip resolves, so click and then use
    # expect()'s auto-retrying assertion instead of a one-shot .check().
    shelf_toggle = page.locator('[data-testid^="shelf-toggle-"]').last
    shelf_toggle.click()
    expect(shelf_toggle).to_be_checked(timeout=5000)

    page.get_by_test_id("nav-shelves").click()
    page.wait_for_selector('[data-testid="shelves-page"]')
    assert "1 books" in page.get_by_test_id("shelf-list").inner_text() or "(1 books)" in page.get_by_test_id("shelf-list").inner_text()


def test_tag_editor_dedups(page, login_as):
    """TC-047 FR-13"""
    login_as("priya@example.com", "readMore26")
    page.wait_for_selector('[data-testid="book-row-4"]')
    page.get_by_test_id("book-link-4").click()
    page.wait_for_selector('[data-testid="book-detail-page"]')
    page.get_by_test_id("tags-input").fill("sci-fi, Sci-Fi, classic")
    page.get_by_test_id("save-tags").click()
    page.wait_for_timeout(300)
    page.reload()
    page.wait_for_selector('[data-testid="tags-input"]')
    value = page.get_by_test_id("tags-input").input_value()
    assert len(value.split(",")) == 2
