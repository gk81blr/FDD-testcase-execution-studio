"""Database client for tests that verify back-end data."""

import os

import pytest

from utils.db_client import DbClient


@pytest.fixture(scope="session")
def db():
    """Test database client. Skips the test if DB_* values are not set in .env."""
    if not os.getenv("DB_HOST") or not os.getenv("DB_NAME"):
        pytest.skip("Set DB_* values in .env")
    return DbClient()
