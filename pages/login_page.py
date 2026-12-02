import re

from playwright.sync_api import Page, expect

from .base_page import BasePage


class LoginPage(BasePage):
    """Sign-in screen. Locators use labels with fallbacks; confirm them with a recording."""

    def __init__(self, page: Page):
        super().__init__(page)
        self.user_input = page.get_by_label(re.compile(r"user ?name|user id|email", re.I)).or_(
            page.locator("input[name*='user' i]")).first
        self.password_input = page.get_by_label(re.compile(r"password", re.I)).or_(
            page.locator("input[type='password']")).first
        self.sign_in_button = page.get_by_role("button", name=re.compile(r"^(next|sign in|log ?in)$", re.I)).first

    def login(self, user: str, password: str) -> None:
        """Sign in with the given user and password."""
        self.fill(self.user_input, user)
        self.fill(self.password_input, password)
        self.click(self.sign_in_button)
        self.page.wait_for_load_state("networkidle")

    def expect_login_error(self) -> None:
        """Check that an invalid sign-in shows an error message."""
        expect(self.page.get_by_text(re.compile(r"invalid|incorrect|not recognized", re.I)).first).to_be_visible()
