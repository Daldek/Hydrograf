"""The depressions in a database of their own (marker ``db``): a run made again."""

import pytest
from sqlalchemy import create_engine, text
from sqlalchemy.orm import Session

from scripts.generate_depressions import insert_depressions
from tests.scratch_db import scratch_database

pytestmark = pytest.mark.db


def _row(volume_m3: float) -> dict[str, object]:
    wkt = "POLYGON((0 0, 10 0, 10 10, 0 10, 0 0))"
    return {
        "wkt": wkt,
        "volume_m3": volume_m3,
        "area_m2": 100.0,
        "max_depth_m": 0.5,
        "mean_depth_m": 0.2,
    }


def test_a_run_made_again_replaces_the_depressions() -> None:
    with scratch_database() as url:
        engine = create_engine(url)

        def volumes() -> list[float]:
            with engine.connect() as db:
                query = "SELECT volume_m3 FROM depressions ORDER BY volume_m3"
                return list(db.execute(text(query)).scalars())

        with Session(engine) as db:
            assert insert_depressions(db, map(_row, (1.0, 2.0)), replace=True) == 2
            assert insert_depressions(db, map(_row, (3.0, 4.0)), replace=True) == 2
        assert volumes() == [3.0, 4.0]
        with Session(engine) as db:
            assert insert_depressions(db, [_row(5.0)]) == 1
        assert volumes() == [3.0, 4.0, 5.0]
        with Session(engine) as db:
            assert insert_depressions(db, [], replace=True) == 0
        assert volumes() == []
        engine.dispose()
