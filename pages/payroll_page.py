import re

from playwright.sync_api import Page, expect

from .base_page import BasePage


class PayrollPage(BasePage):
    """Submit a payroll flow in Oracle Fusion: Navigator > My Client Groups > Payroll > Submit a Flow.
    Locators come from the recording recordings/run_payroll.py (stopped before Submit).
    The AI pipeline may only call the public methods of this class."""

    def __init__(self, page: Page):
        super().__init__(page)
        self.navigator_link = page.get_by_role("link", name="Navigator")
        self.my_client_groups = page.locator("[id$='nvgpgl2_groupNode_workforce_management'] div").filter(
            has_text=re.compile(r"^My Client Groups$"))
        self.payroll_link = page.get_by_role("link", name="Payroll")
        self.submit_a_flow_link = page.get_by_role("link", name="Submit a Flow")
        self.ldg_search_button = page.locator("[id$='ldgSrh::btn']")
        self.payroll_flow_input = page.get_by_role("textbox", name="Payroll Flow")
        self.payroll_input = page.get_by_role("textbox", name="Payroll", exact=True)
        self.payroll_period_input = page.get_by_role("textbox", name="Payroll Period")
        self.submit_button = page.get_by_role("button", name=re.compile(r"^submit$", re.I))

    def open_submit_a_flow(self) -> None:
        """Open the Submit a Flow page from the Navigator (My Client Groups > Payroll)."""
        self.click(self.navigator_link)
        self.click(self.my_client_groups)
        self.click(self.payroll_link)
        self.click(self.submit_a_flow_link)

    def select_legislative_data_group(self, ldg: str) -> None:
        """Choose the Legislative Data Group, e.g. 'AU Legislative Data Group'."""
        self.click(self.ldg_search_button)
        self.click(self.page.get_by_role("gridcell", name=ldg))

    def choose_flow_pattern(self, flow_pattern: str) -> None:
        """Open a flow pattern, e.g. 'Calculate Payroll'."""
        self.click(self.page.get_by_role("link", name=flow_pattern, exact=True))

    def enter_flow_parameters(self, flow_name: str, payroll: str, payroll_period: str) -> None:
        """Enter the Payroll Flow name and pick the Payroll and Payroll Period from their lists. Does not submit."""
        self.fill(self.payroll_flow_input, flow_name)
        self.click(self.payroll_input)
        self.click(self.page.get_by_role("gridcell", name=payroll))
        self.click(self.payroll_period_input)
        self.click(self.page.get_by_role("gridcell", name=payroll_period))

    def expect_flow_parameters(self, flow_name: str, payroll: str) -> None:
        """Check the Payroll Flow name and Payroll show the entered values."""
        expect(self.payroll_flow_input).to_have_value(flow_name)
        expect(self.payroll_input).to_have_value(re.compile(re.escape(payroll), re.I))
        expect(self.payroll_period_input).not_to_have_value("")

    def submit_flow(self) -> None:
        """Submit the flow. Creates payroll results in the environment - roll back afterwards."""
        self.click(self.submit_button)
