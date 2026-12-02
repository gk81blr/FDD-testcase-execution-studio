"""Talent Review - filter meetings by Meeting Status on the facilitator overview (view only).

Feature:     Talent Review facilitator overview (Oracle Fusion, Redwood UI)
Role:        Talent review facilitator
Navigation:  Navigator > My Client Groups > Talent Review > Meeting Status filter > tick statuses > Add
Test data:   statuses from testdata/master_data.json ["Talent Review"]["meeting_statuses"]
             (Canceled, Complete, Process job error, Process job in progress)
Checks:      the Meeting Status filter shows at least as many selected statuses as were ticked
Safety:      view only - the filter changes the list on screen; nothing is saved
Page object: pages/talent_review_page.py (TalentReviewPage)
Recording:   recordings/filter_talent_review_meetings.py
"""

import os

import pytest
from playwright.sync_api import Page

from utils.data_reader import TESTDATA_DIR, read_json

DATA = read_json(TESTDATA_DIR / "master_data.json")["Talent Review"]


@pytest.mark.talent_review
@pytest.mark.regression
def test_filter_talent_review_meetings_by_status(logged_in: Page, talent_review_page):
    """Facilitator filters Talent Review meetings by Meeting Status (Canceled, Complete, Process job error,
    Process job in progress) on the facilitator overview (view only)."""
    statuses = DATA["meeting_statuses"]

    talent_review_page.open_talent_review()
    talent_review_page.filter_meeting_status(statuses)

    talent_review_page.expect_meeting_status_filter(minimum_selected=len(statuses))
    # View only: the filter changes the list on screen; nothing is saved.

    # Demo: keep the page on screen before the browser closes (set DEMO_PAUSE_MS=0 to skip).
    logged_in.wait_for_timeout(int(os.getenv("DEMO_PAUSE_MS", "5000")))
