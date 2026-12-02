import re

from playwright.sync_api import Page, expect

from .base_page import BasePage


class TalentReviewPage(BasePage):
    """Talent Review facilitator overview in Oracle Fusion: Navigator > My Client Groups > Talent Review.
    Locators come from the recording recordings/filter_talent_review_meetings.py."""

    def __init__(self, page: Page):
        super().__init__(page)
        self.navigator_link = page.get_by_role("link", name="Navigator")
        self.my_client_groups = page.locator("[id$='nvgpgl2_groupNode_workforce_management'] div").filter(
            has_text=re.compile(r"^My Client Groups$"))
        self.talent_review_link = page.get_by_role("link", name="Talent Review")
        self.meeting_status_filter = page.get_by_role("button", name=re.compile(r"^Applied Filter: Meeting Status"))
        self.meeting_status_dialog = page.get_by_role("dialog", name="Meeting Status : Dialog")
        self.add_button = page.get_by_role("button", name="Add")

    def open_talent_review(self) -> None:
        """Open the Talent Review facilitator overview from the Navigator (My Client Groups)."""
        self.click(self.navigator_link)
        self.click(self.my_client_groups)
        self.click(self.talent_review_link)
        self.page.wait_for_url(re.compile(r"talent-review-setup/facilitator-overview"), timeout=60_000)

    def filter_meeting_status(self, statuses: list[str]) -> None:
        """Open the Meeting Status filter, tick the given statuses (e.g. 'Canceled', 'Complete') and apply with Add."""
        self.click(self.meeting_status_filter)
        expect(self.meeting_status_dialog).to_be_visible()
        for status in statuses:
            self.meeting_status_dialog.get_by_role("checkbox", name=status, exact=True).check()
        self.click(self.add_button)

    def expect_meeting_status_filter(self, minimum_selected: int) -> None:
        """Check the Meeting Status filter chip shows at least this many selected statuses."""
        expect(self.meeting_status_filter).to_be_visible()
        label = self.meeting_status_filter.get_attribute("aria-label") or self.meeting_status_filter.inner_text()
        count = int((re.search(r"Meeting Status\D*(\d+)", label) or re.search(r"(\d+)", label)).group(1))
        assert count >= minimum_selected, f"Meeting Status filter shows {count}, expected at least {minimum_selected}"
