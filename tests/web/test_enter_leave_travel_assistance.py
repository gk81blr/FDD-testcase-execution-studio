import os
import time
from datetime import date, timedelta

import pytest
from playwright.sync_api import Page

DATE_FORMAT = "%d-%m-%Y"  # format shown on the LTA page, e.g. 09-09-2026


@pytest.mark.payroll
@pytest.mark.regression
def test_enter_leave_travel_assistance(logged_in: Page, lta_claim_page):
    """Employee enters a Leave Travel Assistance claim: adds a journey with name and from/to dates (not saved)."""
    journey_name = f"Travel plan {time.strftime('%H%M%S')}"
    from_date = date.today().strftime(DATE_FORMAT)
    to_date = (date.today() + timedelta(days=7)).strftime(DATE_FORMAT)

    lta_claim_page.open_lta_claim()
    lta_claim_page.add_journey(journey_name, from_date, to_date)

    lta_claim_page.expect_journey(journey_name, from_date, to_date)
    # Sample only: the claim is not saved or submitted, so no data is created.

    # Demo: keep the filled page on screen before the browser closes (set DEMO_PAUSE_MS=0 to skip).
    logged_in.wait_for_timeout(int(os.getenv("DEMO_PAUSE_MS", "5000")))
