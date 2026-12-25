"""Migration 009, against PostGIS: only the PMAXTP rows go (ADR-099)."""

import pytest
from sqlalchemy import create_engine, inspect, text

from tests.conftest_db import requires_db
from tests.scratch_db import migrate, scratch_database

pytestmark = [pytest.mark.db, requires_db]

TABLE = "precipitation_data"
INSERT = text(
    f"INSERT INTO {TABLE} (geom, duration, probability, precipitation_mm, source) "
    "VALUES (ST_SetSRID(ST_MakePoint(:easting, 500000), 2180), '1h', 1, 45, :source)"
)


def tables(engine) -> set[str]:
    return set(inspect(engine).get_table_names())


@pytest.mark.parametrize(
    ("sources", "left"),
    [
        (["IMGW_PMAXTP", "IMGW_PMAXTP"], None),
        ([], None),
        (["IMGW_PMAXTP", "OWN_GAUGE"], ["OWN_GAUGE"]),
    ],
    ids=["pmaxtp-only", "empty", "another-source"],
)
def test_only_the_pmaxtp_rows_are_deleted(sources, left):
    with scratch_database("008") as url:
        engine = create_engine(url)
        with engine.begin() as connection:
            for number, source in enumerate(sources):
                connection.execute(
                    INSERT, {"easting": 600000 + number, "source": source}
                )
            connection.execute(
                text("INSERT INTO feedback (message) VALUES ('a report')")
            )
        before = tables(engine)
        columns = inspect(engine).get_indexes(TABLE)

        migrate(url, "upgrade", "009")

        with engine.connect() as connection:
            if left is None:
                assert tables(engine) == before - {TABLE}
            else:
                assert tables(engine) == before
                rows = connection.execute(text(f"SELECT source FROM {TABLE}"))
                assert list(rows.scalars()) == left
            reports = connection.execute(text("SELECT message FROM feedback"))
            assert list(reports.scalars()) == ["a report"]

        migrate(url, "downgrade", "008")

        assert tables(engine) == before
        assert inspect(engine).get_indexes(TABLE) == columns
        migrate(url, "upgrade", "009")
        engine.dispose()
