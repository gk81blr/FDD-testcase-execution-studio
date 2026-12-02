import re

from playwright.sync_api import Page, expect

from .base_page import BasePage


class TimeManagementPage(BasePage):
    """Time Management activity center in Oracle Fusion: Navigator > My Client Groups > Time Management.
    Locators come from the recording recordings/open_allocation_assignments.py."""

    def __init__(self, page: Page):
        super().__init__(page)
        self.navigator_link = page.get_by_role("link", name="Navigator")
        self.my_client_groups = page.locator("[id$='nvgpgl2_groupNode_workforce_management'] div").filter(
            has_text=re.compile(r"^My Client Groups$"))
        self.time_management_link = page.get_by_role("link", name="Time Management")
        self.worker_search = page.get_by_role("textbox", name="Search for worker")
        self.quick_actions_button = page.get_by_role("button", name="View Quick Actions")
        self.all_actions_link = page.get_by_role("link", name="View all actions")

    def open_time_management(self) -> None:
        """Open the Time Management activity center from the Navigator (My Client Groups)."""
        self.click(self.navigator_link)
        self.click(self.my_client_groups)
        self.click(self.time_management_link)
        self.page.wait_for_url(re.compile(r"wfm/activity-center"), timeout=60_000)

    def select_worker(self, worker: str) -> None:
        """Search for a worker by person number or name and open them, e.g. 'E21454'."""
        self.click(self.worker_search)
        self.fill(self.worker_search, worker)
        self.click(self.page.get_by_text(worker, exact=True).first)

    def open_worker_action(self, action: str) -> None:
        """Open one of the worker's actions from View Quick Actions > View all actions, e.g. 'Allocation Assignments'."""
        self.click(self.quick_actions_button)
        self.click(self.all_actions_link)
        self.click(self.page.get_by_text(action, exact=True).last)

    def expect_action_opened(self, action: str) -> None:
        """Check the action's page or panel is shown."""
        expect(self.page.get_by_text(action).first).to_be_visible(timeout=60_000)
