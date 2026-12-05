"""TC-051, TC-052 -- FR-17, FR-18."""
from playwright.sync_api import expect


def test_set_goal_shows_progress(page, login_as):
    """TC-051 FR-17"""
    login_as("priya@example.com", "readMore26")
    page.get_by_test_id("nav-goal").click()
    page.wait_for_selector('[data-testid="goal-page"]')
    page.get_by_test_id("goal-target-input").fill("10")
    page.get_by_test_id("goal-save-button").click()
    # goal-books-read is already present before the save (seeded goal_set is
    # already true), and books_read (2) happens to be unchanged by this save,
    # so its mere presence doesn't prove the save+refetch round trip is done.
    # target_books (24 -> 10) is the field that actually changes, so assert
    # on it with an auto-retrying expectation rather than racing a plain
    # equality check against the async save.
    expect(page.get_by_test_id("goal-target-books")).to_have_text("10", timeout=5000)
    assert page.get_by_test_id("goal-books-read").inner_text() == "2"
    assert page.get_by_test_id("goal-percent").inner_text() == "20"


def test_stats_dashboard_renders(page, login_as):
    """TC-052 FR-18"""
    login_as("priya@example.com", "readMore26")
    page.get_by_test_id("nav-stats").click()
    page.wait_for_selector('[data-testid="stats-summary"]')
    assert page.get_by_test_id("stats-books-finished").inner_text() == "2"
    assert page.get_by_test_id("stats-average-rating").inner_text() == "5"
