from playwright.sync_api import Locator, Page, expect


class BasePage:
    """Shared actions for every page object. Page classes keep only their own locators and actions."""

    def __init__(self, page: Page):
        self.page = page

    def open(self, path: str = "/") -> None:
        """Open a path relative to APP_URL."""
        self.page.goto(path)
        self.page.wait_for_load_state("domcontentloaded")

    def fill(self, locator: Locator, value: str) -> None:
        locator.fill(str(value))

    def click(self, locator: Locator) -> None:
        locator.click()

    def expect_visible(self, locator: Locator) -> None:
        expect(locator).to_be_visible()

    def expect_text(self, locator: Locator, text: str) -> None:
        expect(locator).to_contain_text(text)
