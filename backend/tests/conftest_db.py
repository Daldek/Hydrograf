"""
Database fixtures for integration and performance tests.

These fixtures connect to a real PostGIS database and load
synthetic test data. Tests using these fixtures are skipped
when PostGIS is not available.
"""

import os
import pathlib
import subprocess
import sys
import tempfile
from collections.abc import Iterator
from contextlib import contextmanager

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url
from sqlalchemy.orm import sessionmaker

from core.config import Settings

# The API's role of a test database (ADR-098)
API_ROLE = "hydro_api"
API_PASSWORD = "hydro_api_password"


def _get_db_url() -> str:
    """Get database URL from environment (as the API reads it) or default."""
    if os.environ.get("DATABASE_URL"):
        return Settings(_env_file=None).database_url
    return "postgresql://hydro_user:hydro_password@localhost:5432/hydro_db"


@contextmanager
def environment_of(url: str) -> Iterator[dict[str, str]]:
    """Yield the environment of a process on the database ``url``.

    Its password is in a file alone, as the settings take it (Nogat DEV-13.1).
    """
    address = make_url(url)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8") as password:
        password.write(address.password or "")
        password.flush()
        bare = address._replace(password=None)
        yield {
            **os.environ,
            "DATABASE_URL": bare.render_as_string(hide_password=False),
            "POSTGRES_PASSWORD_FILE": password.name,
        }


def _db_available() -> bool:
    """Check if PostGIS database is available."""
    try:
        engine = create_engine(_get_db_url())
        with engine.connect() as conn:
            conn.execute(text("SELECT PostGIS_Version()"))
        engine.dispose()
        return True
    except Exception:
        return False


def prepare_database(url: str) -> None:
    """Migrate the database ``url`` and set up the API's role, as its administrator.

    In a process of its own: Alembic's ``env.py`` reads the database from the settings
    and configures logging, which must not leak into the test session.
    """
    with (
        environment_of(url) as environment,
        tempfile.NamedTemporaryFile("w", encoding="utf-8") as password,
    ):
        password.write(API_PASSWORD)
        password.flush()
        subprocess.run(
            [sys.executable, "-m", "scripts.migrate_database"],
            cwd=pathlib.Path(__file__).resolve().parent.parent,
            env={
                **environment,
                "POSTGRES_API_USER": API_ROLE,
                "POSTGRES_API_PASSWORD_FILE": password.name,
            },
            check=True,
            capture_output=True,
            text=True,
        )


def api_role_url(url: str) -> str:
    """Return ``url`` as the API's role connects to it."""
    return (
        make_url(url)
        .set(username=API_ROLE, password=API_PASSWORD)
        .render_as_string(hide_password=False)
    )


requires_db = pytest.mark.skipif(not _db_available(), reason="PostGIS not available")


@pytest.fixture(scope="session")
def db_engine():
    """Create SQLAlchemy engine for the test database.

    An administrator's ``DATABASE_URL`` prepares the database and the tests run as the
    API's role; any other role (a deployment's, for the timing tests) is used as it is.
    """
    url = _get_db_url()
    engine = create_engine(url)
    with engine.connect() as conn:
        administrator = conn.execute(
            text("SELECT rolsuper FROM pg_roles WHERE rolname = current_user")
        ).scalar_one()
    if administrator:
        engine.dispose()
        prepare_database(url)
        engine = create_engine(api_role_url(url))
    yield engine
    engine.dispose()


@pytest.fixture(scope="session")
def setup_test_data(db_engine):
    """Load synthetic test data from SQL fixture. Clean up after all tests."""
    sql_path = pathlib.Path(__file__).parent / "fixtures" / "test_catchments.sql"
    sql = sql_path.read_text()

    # Use raw DBAPI connection for multi-statement SQL
    raw_conn = db_engine.raw_connection()
    try:
        cursor = raw_conn.cursor()
        cursor.execute(sql)
        raw_conn.commit()
        cursor.close()
    except Exception:
        raw_conn.rollback()
        raise
    finally:
        raw_conn.close()

    yield

    # Cleanup: remove test data (segment_idx >= 9000)
    with db_engine.connect() as conn:
        conn.execute(text("DELETE FROM stream_catchments WHERE segment_idx >= 9000"))
        conn.execute(text("DELETE FROM stream_network WHERE segment_idx >= 9000"))
        conn.commit()


@pytest.fixture
def db_session(db_engine, setup_test_data):
    """Per-test database session with rollback."""
    Session = sessionmaker(bind=db_engine)
    session = Session()
    yield session
    session.rollback()
    session.close()
