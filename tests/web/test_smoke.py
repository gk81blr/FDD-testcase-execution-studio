import pytest
from playwright.sync_api import Page, expect


@pytest.mark.smoke
def test_app_opens(page: Page, base_url):
    """Application home page opens."""
    if not base_url:
        pytest.skip("Set APP_URL in .env")
    page.goto("/")
    expect(page.locator("body")).to_be_visible()
