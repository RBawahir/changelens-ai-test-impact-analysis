"""TC-043, TC-044, TC-045 -- FR-07, FR-08, FR-09, FR-10."""
from playwright.sync_api import expect


def test_only_valid_transitions_shown(page, login_as):
    """TC-043 FR-07 -- book id 4 (Educated) is seeded as want_to_read."""
    login_as("priya@example.com", "readMore26")
    page.wait_for_selector('[data-testid="book-row-4"]')
    page.get_by_test_id("book-link-4").click()
    page.wait_for_selector('[data-testid="book-detail-page"]')
    assert page.locator('[data-testid="status-to-reading"]').is_visible()
    assert page.locator('[data-testid="status-to-finished"]').count() == 0
    assert page.locator('[data-testid="status-to-abandoned"]').count() == 0


def test_progress_updates_percent_display(page, login_as):
    """TC-044 FR-08 -- book id 3 (The Hobbit, 310 pages) is seeded as reading."""
    login_as("priya@example.com", "readMore26")
    page.wait_for_selector('[data-testid="book-row-3"]')
    page.get_by_test_id("book-link-3").click()
    page.wait_for_selector('[data-testid="book-detail-page"]')
    page.get_by_test_id("current-page-input").fill("155")
    page.get_by_test_id("save-progress").click()
    expect(page.get_by_test_id("percent-complete")).to_contain_text("50%", timeout=5000)


def test_rating_form_gated_by_status(page, login_as):
    """TC-045 FR-09, FR-10 -- book id 4 (Educated) starts want_to_read."""
    login_as("priya@example.com", "readMore26")
    page.wait_for_selector('[data-testid="book-row-4"]')
    page.get_by_test_id("book-link-4").click()
    page.wait_for_selector('[data-testid="book-detail-page"]')
    assert page.locator('[data-testid="rating-input"]').count() == 0

    page.get_by_test_id("status-to-reading").click()
    page.wait_for_selector('[data-testid="current-page-input"]')
    page.get_by_test_id("status-to-finished").click()
    page.wait_for_selector('[data-testid="rating-input"]')
    page.get_by_test_id("rating-input").fill("4")
    page.get_by_test_id("save-rating").click()
    page.wait_for_timeout(300)
    assert page.get_by_test_id("book-detail-status").inner_text() == "finished"
