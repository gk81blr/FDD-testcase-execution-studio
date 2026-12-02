import pytest


@pytest.mark.db
@pytest.mark.smoke
def test_database_reachable(db):
    """One round trip to the test database."""
    assert db.query_one("SELECT 1 AS ok")["ok"] == 1
