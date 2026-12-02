"""pytest entry point: loads .env, registers the fixtures in fixtures/, and applies the review gate."""

import os

import pytest
from dotenv import load_dotenv

load_dotenv()

# Fixtures live in the fixtures/ folder; pytest loads them from here.
pytest_plugins = [
    "fixtures.config_fixtures",
    "fixtures.page_fixtures",
    "fixtures.db_fixtures",
]


# These two override fixtures of the pytest-playwright plugin, so they must stay in conftest.py
# (fixtures loaded through pytest_plugins do not reliably win over the plugin's own).
@pytest.fixture(scope="session")
def base_url():
    """APP_URL from .env; page.goto("/path") is relative to it."""
    return os.getenv("APP_URL") or None


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    """Browser options for every test: ignore HTTPS errors, fixed window size."""
    return {**browser_context_args, "ignore_https_errors": True, "viewport": {"width": 1366, "height": 768}}


def pytest_collection_modifyitems(items):
    """Review gate: AI-generated tests run only after a person sets STATUS: approved in the file header."""
    for item in items:
        path = item.path
        if path.parent.name == "generated":
            first_line = path.read_text(encoding="utf-8").splitlines()[0] if path.exists() else ""
            if "STATUS: approved" not in first_line:
                item.add_marker(pytest.mark.skip(
                    reason="Generated test needs review: python -m ai_pipeline approve-tests <REQ> <case id>"))
