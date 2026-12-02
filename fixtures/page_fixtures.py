"""Page objects handed to tests by name, plus the signed-in page.
Add one fixture here for every new page class in pages/."""

import os

import pytest

from pages.login_page import LoginPage
from pages.lta_claim_page import LtaClaimPage
from pages.payroll_page import PayrollPage
from pages.talent_review_page import TalentReviewPage
from pages.time_management_page import TimeManagementPage


@pytest.fixture
def login_page(page):
    return LoginPage(page)


@pytest.fixture
def payroll_page(page):
    return PayrollPage(page)


@pytest.fixture
def lta_claim_page(page):
    return LtaClaimPage(page)


@pytest.fixture
def time_management_page(page):
    return TimeManagementPage(page)


@pytest.fixture
def talent_review_page(page):
    return TalentReviewPage(page)


@pytest.fixture
def logged_in(page, base_url, login_page, credentials):
    """Opens the app and signs in with the test user from .env."""
    if not base_url:
        if os.getenv("APP_URL"):  # set in .env but not reaching the test: a fixture is overriding ours - fail loudly
            pytest.fail("APP_URL is set in .env but base_url is empty: another base_url fixture is overriding "
                        "the one in conftest.py.")
        pytest.skip("Set APP_URL in .env")
    login_page.open(os.getenv("APP_START_PATH", "/"))  # app page that redirects to sign-in
    login_page.login(credentials["user"], credentials["password"])
    return page
