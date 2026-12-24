"""Migration 010, against PostGIS: no report is dropped (ADR-104)."""

import subprocess
from typing import Any

import pytest
from sqlalchemy import create_engine, inspect, text

from tests.conftest_db import requires_db
from tests.scratch_db import migrate, scratch_database

pytestmark = [pytest.mark.db, requires_db]


def shape(engine) -> list[Any]:
    inspector = inspect(engine)
    columns = [
        (c["name"], str(c["type"]), c["nullable"], c["default"], c["comment"])
        for c in inspector.get_columns("feedback")
    ]
    checks = sorted(c["sqltext"] for c in inspector.get_check_constraints("feedback"))
    return [*columns, *checks, inspector.get_indexes("feedback")]


def test_the_table_goes_only_when_no_report_is_left():
    with scratch_database("009") as url:
        engine = create_engine(url)
        before = shape(engine)
        with engine.begin() as connection:
            connection.execute(
                text("INSERT INTO feedback (message) VALUES ('a report')")
            )

        with pytest.raises(subprocess.CalledProcessError) as refused:
            migrate(url, "upgrade", "010")
        assert "still holds 1 report" in refused.value.stderr
        assert "DELETE FROM feedback" in refused.value.stderr

        with engine.begin() as connection:
            query = text("SELECT version_num FROM alembic_version")
            assert connection.execute(query).scalar_one() == "009"
            assert connection.execute(text("DELETE FROM feedback")).rowcount == 1

        migrate(url, "upgrade", "010")
        assert not inspect(engine).has_table("feedback")

        migrate(url, "downgrade", "009")
        assert shape(engine) == before
        engine.dispose()
