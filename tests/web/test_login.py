import os
import pytest
from playwright.sync_api import Page, expect


@pytest.mark.smoke
def test_valid_login(logged_in: Page):
    """User signs in with a valid test user and the home page is shown."""
    expect(logged_in.locator("body")).to_be_visible()


@pytest.mark.regression
def test_invalid_login_shows_error(page: Page, base_url, login_page, credentials):
    """Sign-in with a wrong password shows an error and stays on the sign-in page."""
    if not base_url:
        pytest.skip("Set APP_URL in .env")
    login_page.open(os.getenv("APP_START_PATH", "/"))
    login_page.login(credentials["user"], "wrong-password-123")
    login_page.expect_login_error()
