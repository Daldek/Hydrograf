"""A private, migrated PostGIS database for tests that publish whole runs.

``publish_run`` replaces *all* DEM-derived streams and sub-catchments, so a test of it
must not run on the shared test database, whose rows other tests rely on.
``scratch_database`` creates a database of its own on the server of ``DATABASE_URL``
(an administrator: superuser rights for the PostGIS extension of migration 001 and the
API's role), prepares it and drops it again. A database at ``head`` is prepared as a
deployment's is, by ``scripts.migrate_database``, and its URL connects as the API's own
role, which is no superuser (ADR-098); one at an older revision, for the tests of the
migrations, only gets the migrations and keeps the administrator's URL.
"""

import subprocess
import sys
import uuid
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from sqlalchemy import create_engine, text
from sqlalchemy.engine import make_url

from tests.conftest_db import (
    _get_db_url,
    api_role_url,
    environment_of,
    prepare_database,
)

_BACKEND = Path(__file__).resolve().parent.parent


def migrate(url: str, command: str, revision: str) -> None:
    """Run ``alembic <command> <revision>`` of the backend on the database ``url``.

    ``command`` is ``upgrade`` or ``downgrade``. Alembic runs in a process of its own:
    its ``env.py`` reads the database from ``DATABASE_URL`` and configures logging,
    which must not leak into the test session.
    """
    with environment_of(url) as environment:
        subprocess.run(
            [sys.executable, "-m", "alembic", command, revision],
            cwd=_BACKEND,
            env=environment,
            check=True,
            capture_output=True,
            text=True,
        )


@contextmanager
def scratch_database(revision: str = "head") -> Iterator[str]:
    """Create a database migrated to ``revision``; yield its URL; drop it afterwards.

    The URL is that of the API's role at ``head``, else the administrator's.
    """
    base = make_url(_get_db_url())
    name = f"hydro_scratch_{uuid.uuid4().hex[:12]}"
    admin = create_engine(base.set(database="postgres"), isolation_level="AUTOCOMMIT")
    try:
        with admin.connect() as connection:
            connection.execute(text(f'CREATE DATABASE "{name}"'))
        url = base.set(database=name).render_as_string(hide_password=False)
        try:
            if revision == "head":
                prepare_database(url)
                yield api_role_url(url)
            else:
                migrate(url, "upgrade", revision)
                yield url
        finally:
            with admin.connect() as connection:
                connection.execute(
                    text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)')
                )
    finally:
        admin.dispose()
