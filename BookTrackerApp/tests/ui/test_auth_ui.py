"""TC-037, TC-038 -- FR-01, FR-02."""
import uuid

from conftest import BASE_URL


def test_register_flow(page):
    """TC-037 FR-01"""
    page.goto(f"{BASE_URL}/register")
    email = f"ui-{uuid.uuid4().hex[:8]}@example.com"
    page.get_by_test_id("register-email").fill(email)
    page.get_by_test_id("register-password").fill("goodPass1")
    page.get_by_test_id("register-submit").click()
    page.wait_for_selector('[data-testid="library-page"]')


def test_login_flow_and_error(page, login_as):
    """TC-038 FR-02"""
    page.goto(f"{BASE_URL}/login")
    page.get_by_test_id("login-email").fill("priya@example.com")
    page.get_by_test_id("login-password").fill("wrong-password")
    page.get_by_test_id("login-submit").click()
    page.wait_for_selector('[data-testid="login-error"]')

    login_as("priya@example.com", "readMore26")
    assert "library" in page.url or page.locator('[data-testid="library-page"]').is_visible()
