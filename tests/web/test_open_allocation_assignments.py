"""Time Management - open a worker's Allocation Assignments (view only).

Feature:     Time Management activity center (Oracle Fusion, Redwood UI)
Role:        Time manager
Navigation:  Navigator > My Client Groups > Time Management > search worker >
             View Quick Actions > View all actions > Allocation Assignments
Test data:   worker from testdata/master_data.json ["Time Management"]["worker"] (e.g. E21454)
Checks:      the Allocation Assignments page or panel opens for the selected worker
Safety:      view only - nothing is changed or saved in the shared pod
Page object: pages/time_management_page.py (TimeManagementPage)
Recording:   recordings/open_allocation_assignments.py
"""

import os

import pytest
from playwright.sync_api import Page

from utils.data_reader import TESTDATA_DIR, read_json

DATA = read_json(TESTDATA_DIR / "master_data.json")["Time Management"]


@pytest.mark.time_management
@pytest.mark.regression
def test_open_worker_allocation_assignments(logged_in: Page, time_management_page):
    """Time manager opens a worker's Allocation Assignments from the Time Management activity center (view only)."""
    time_management_page.open_time_management()
    time_management_page.select_worker(DATA["worker"])
    time_management_page.open_worker_action("Allocation Assignments")

    time_management_page.expect_action_opened("Allocation Assignments")
    # View only: nothing is changed or saved.

    # Demo: keep the page on screen before the browser closes (set DEMO_PAUSE_MS=0 to skip).
    logged_in.wait_for_timeout(int(os.getenv("DEMO_PAUSE_MS", "5000")))
