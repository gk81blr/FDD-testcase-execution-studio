import os
import time

import pytest
from playwright.sync_api import Page

from utils.data_reader import TESTDATA_DIR, read_json

MASTER = read_json(TESTDATA_DIR / "master_data.json")["GP India"]


@pytest.mark.payroll
@pytest.mark.regression
def test_submit_payroll_flow_parameters(logged_in: Page, payroll_page):
    """Payroll administrator fills the Calculate Payroll flow (LDG, Payroll Flow name, Payroll, Payroll Period)
    with the default master data; demo stops before Submit, so no payroll is run."""
    flow_name = f"{MASTER['payroll_flow_prefix']}_{time.strftime('%m%d_%H%M%S')}"  # new value per run

    payroll_page.open_submit_a_flow()
    payroll_page.select_legislative_data_group(MASTER["legislative_data_group"])
    payroll_page.choose_flow_pattern(MASTER["flow_pattern"])
    payroll_page.enter_flow_parameters(flow_name, MASTER["payroll"], MASTER["payroll_period"])

    payroll_page.expect_flow_parameters(flow_name, MASTER["payroll"])
    # Demo only: payroll_page.submit_flow() is NOT called, so nothing is created in the shared pod.

    # Demo: keep the filled page on screen before the browser closes (set DEMO_PAUSE_MS=0 to skip).
    logged_in.wait_for_timeout(int(os.getenv("DEMO_PAUSE_MS", "5000")))
