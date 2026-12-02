import re

from playwright.sync_api import Page, expect

from .base_page import BasePage


class LtaClaimPage(BasePage):
    """Leave Travel Assistance (LTA) claim in Oracle Fusion: Navigator > Me > Pay > Leave Travel Assistance Claim.
    Locators come from the recording recordings/enter_leave_travel_assistance.py."""

    def __init__(self, page: Page):
        super().__init__(page)
        self.navigator_link = page.get_by_role("link", name="Navigator")
        self.me_group = page.locator("[id$='nvgpgl2_groupNode_my_information'] div").filter(
            has_text=re.compile(r"^Me$"))
        self.pay_link = page.get_by_role("link", name="Pay")
        self.lta_claim_link = page.get_by_role("link", name="Leave Travel Assistance Claim")
        self.add_button = page.get_by_role("button", name="Add")
        self.journey_name_input = page.get_by_role("textbox", name="Journey Name")
        # Oracle JET date inputs; the id contains '|', so an attribute selector is used. Role + label as fallback.
        self.from_date_input = page.locator('[id="ORA_HRX_IN_LTA_JOURNEY_FROM_DATE|input"]').or_(
            page.get_by_role("combobox", name="From Date")).first
        self.to_date_input = page.locator('[id="ORA_HRX_IN_LTA_JOURNEY_TO_DATE|input"]').or_(
            page.get_by_role("combobox", name="To Date")).first

    def open_lta_claim(self) -> None:
        """Open the Leave Travel Assistance Claim page from the Navigator (Me > Pay)."""
        self.click(self.navigator_link)
        self.click(self.me_group)
        self.click(self.pay_link)
        self.click(self.lta_claim_link)
        self.page.wait_for_url(re.compile(r"in-leave-travel-allowance"), timeout=60_000)

    def _type_date(self, locator, value: str) -> None:
        locator.fill(value)
        locator.press("Tab")  # commits the value and closes the calendar popup

    def add_journey(self, journey_name: str, from_date: str, to_date: str) -> None:
        """Add a journey with a name and from/to dates typed as DD-MM-YYYY. Does not save."""
        self.click(self.add_button)
        self.fill(self.journey_name_input, journey_name)
        self._type_date(self.from_date_input, from_date)
        self._type_date(self.to_date_input, to_date)

    def expect_journey(self, journey_name: str, from_date: str, to_date: str) -> None:
        """Check the journey name and from/to dates show the entered values."""
        expect(self.journey_name_input).to_have_value(journey_name)
        expect(self.from_date_input).to_have_value(from_date)
        expect(self.to_date_input).to_have_value(to_date)
