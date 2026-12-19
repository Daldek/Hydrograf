"""
Integration tests for the health endpoint (Nogat AGI-6.11, DEV-15.21).
"""

import logging
from collections.abc import Iterator
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import OperationalError

from api.main import app
from core.database import get_db
from core.version import get_version


@pytest.fixture
def client():
    """Create test client."""
    return TestClient(app)


@pytest.fixture
def mock_db_session() -> Iterator[MagicMock]:
    """A database session that answers, given to the app for the test."""
    session = MagicMock()
    app.dependency_overrides[get_db] = lambda: session
    yield session
    app.dependency_overrides.clear()


@pytest.fixture
def database_down(mock_db_session: MagicMock) -> MagicMock:
    """A database session whose query fails as it does when PostGIS is down."""
    mock_db_session.execute.side_effect = OperationalError(
        "SELECT 1", {}, ConnectionRefusedError("connection refused by db:5432")
    )
    return mock_db_session


def test_health_answers_200_ok_when_the_database_answers(client, mock_db_session):
    """GET and HEAD answer 200 ok and are never cached."""
    response = client.get("/health")
    head = client.head("/health")

    assert response.status_code == 200
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {
        "status": "ok",
        "app": "hydrograf",
        "version": get_version(),
    }
    assert head.status_code == 200
    assert head.headers["cache-control"] == "no-store"


def test_health_answers_503_failed_when_the_database_is_down(
    client, database_down, caplog
):
    """GET and HEAD answer 503 failed with the reason database_unavailable; the
    exception's text goes to the application log, never into the answer."""
    with caplog.at_level(logging.WARNING):
        response = client.get("/health")
    head = client.head("/health")

    assert response.status_code == 503
    assert response.headers["cache-control"] == "no-store"
    assert response.json() == {
        "status": "failed",
        "app": "hydrograf",
        "version": get_version(),
        "reason": "database_unavailable",
    }
    assert head.status_code == 503
    assert head.headers["cache-control"] == "no-store"
    assert "connection refused by db:5432" in caplog.text


def test_root_endpoint(client):
    """Test root endpoint returns API info."""
    response = client.get("/")

    assert response.status_code == 200
    data = response.json()
    assert "message" in data
    assert data["message"] == "Hydrograf API"
