"""Settings from .env and browser options."""

import os

import pytest


@pytest.fixture(scope="session")
def credentials():
    """Test user from .env (APP_USER / APP_PASSWORD). Skips the test if missing."""
    user, password = os.getenv("APP_USER"), os.getenv("APP_PASSWORD")
    if not user or not password:
        pytest.skip("Set APP_USER and APP_PASSWORD in .env")
    return {"user": user, "password": password}
