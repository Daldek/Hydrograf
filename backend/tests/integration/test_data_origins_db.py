"""Migration 010 and the origins the loaders write, against PostGIS (DAT-7.1)."""

import geopandas as gpd
import numpy as np
import pytest
from shapely.geometry import LineString, box
from sqlalchemy import create_engine, inspect, text
from sqlalchemy.orm import Session

from core.data_origins import (
    LOADED_SETS,
    Origin,
    copy_origins,
    read_origins,
    record_origins,
    run_id,
)
from tests.conftest_db import requires_db
from tests.scratch_db import migrate, scratch_database

pytestmark = [pytest.mark.db, requires_db]

SHEET = Origin("a" * 64, "GUGIK", "pl.gugik.nmt_5m", "nmt/x/versions/1", "N-33-1")
NEWER = Origin("b" * 64, "GUGIK", "pl.gugik.nmt_5m", "nmt/x/versions/2", "N-33-1")
OTHER = Origin("c" * 64, "GUGIK", "pl.gugik.nmt_5m", "nmt/y/versions/1", "N-33-2")

SQUARE = "ST_Multi(ST_MakeEnvelope(1, 1, 2, 2, 2180))"
# A row of each table that holds a set, and of the two others with a moment
ROWS = (
    "INSERT INTO land_cover (geom, category, imperviousness, bdot_class) "
    f"VALUES ({SQUARE}, 'woda', 1.0, 'PTWP')",
    f"INSERT INTO soil_hsg (geom, hsg_group, area_m2) VALUES ({SQUARE}, 'B', 1)",
    "INSERT INTO sewer_nodes (id, geom, node_type, component_id, updated_at) VALUES "
    "(1, ST_SetSRID(ST_MakePoint(1, 1), 2180), 'outlet', 1, '2026-07-01 12:00:00')",
    "INSERT INTO feedback (message) VALUES ('a report')",
)
TABLES = ("land_cover", "soil_hsg", "sewer_nodes", "feedback")


def _contents(engine) -> dict[str, list[tuple[str, ...]]]:
    """Every row of the filled tables, the moments as UTC texts without a zone."""
    with engine.connect() as db:
        db.execute(text("SET TIME ZONE 'UTC'"))
        return {
            table: [
                tuple(str(value).removesuffix("+00:00") for value in row)
                for row in db.execute(text(f"SELECT * FROM {table} ORDER BY id"))
            ]
            for table in TABLES
        }


def _types(engine) -> dict[str, str]:
    query = text(
        "SELECT table_name, data_type FROM information_schema.columns "
        "WHERE column_name = 'updated_at' AND table_schema = 'public'"
    )
    with engine.connect() as db:
        return {row.table_name: row.data_type for row in db.execute(query)}


@pytest.mark.parametrize("filled", [False, True], ids=["empty", "filled"])
def test_the_upgrade_keeps_every_row_and_there_is_a_way_back(filled):
    with scratch_database("009") as url:
        engine = create_engine(url)
        # A server in another zone: the values are still read as UTC
        with engine.connect().execution_options(isolation_level="AUTOCOMMIT") as db:
            name = db.execute(text("SELECT current_database()")).scalar_one()
            db.execute(
                text(f"ALTER DATABASE \"{name}\" SET timezone = 'Europe/Warsaw'")
            )
        engine.dispose()
        if filled:
            with engine.begin() as db:
                for statement in ROWS:
                    db.execute(text(statement))
        before, types = _contents(engine), _types(engine)
        assert set(types.values()) == {"timestamp without time zone"}

        migrate(url, "upgrade", "010")

        assert _contents(engine) == before
        assert set(_types(engine)) == set(types)
        assert set(_types(engine).values()) == {"timestamp with time zone"}
        with Session(engine) as db:
            origins = read_origins(db)
        assert [row.pop("loaded_set") for row in origins] == (
            ["land_cover", "sewers", "soil_hsg"] if filled else []
        )
        assert all(value is None for row in origins for value in row.values())

        migrate(url, "downgrade", "009")

        assert _contents(engine) == before
        assert _types(engine) == types
        assert "data_origins" not in inspect(engine).get_table_names()
        migrate(url, "upgrade", "010")
        engine.dispose()


@pytest.fixture(scope="module")
def database():
    with scratch_database() as url:
        engine = create_engine(url)
        yield engine
        engine.dispose()


def _sums(db: Session, loaded_set: str) -> list[str | None]:
    return [r["sha256"] for r in read_origins(db) if r["loaded_set"] == loaded_set]


def test_the_api_role_records_and_reads_origins(database):
    with Session(database) as db:
        db.execute(text("INSERT INTO data_origins (loaded_set) VALUES ('streams')"))
        record_origins(db, "streams", [SHEET, OTHER], whole=False)
        # Rows of an unknown origin are still there beside the new ones
        assert _sums(db, "streams") == [None, SHEET.sha256, OTHER.sha256]
        record_origins(db, "streams", [NEWER], whole=False)
        assert _sums(db, "streams") == [None, OTHER.sha256, NEWER.sha256]
        record_origins(db, "streams", [SHEET], whole=True)
        assert _sums(db, "streams") == [SHEET.sha256]
        copy_origins(db, "streams", "depressions")
        [row] = [r for r in read_origins(db) if r["loaded_set"] == "depressions"]
        assert (row["sha256"], row["run_id"]) == (SHEET.sha256, run_id())
        assert row["loaded_at"].tzinfo is not None
        for name in LOADED_SETS:
            record_origins(db, name, [SHEET], whole=True)


def test_an_import_of_land_cover_writes_its_origin(database, tmp_path):
    from scripts.import_landcover import import_landcover

    package = tmp_path / "0207.gpkg"
    gpd.GeoDataFrame(
        {"RODZAJ": ["las"]}, geometry=[box(1000, 1000, 1100, 1100)], crs="EPSG:2180"
    ).to_file(package, layer="OT_PTLZ_A", driver="GPKG")

    url = database.url.render_as_string(hide_password=False)
    import_landcover(package, database_url=url)
    import_landcover(package, database_url=url)

    with Session(database) as db:
        [origin] = [r for r in read_origins(db) if r["loaded_set"] == "land_cover"]
        assert db.execute(text("SELECT count(*) FROM land_cover")).scalar_one() == 1
    assert origin["sha256"] is not None
    assert origin["loaded_at"] is not None


def test_a_processed_dem_writes_the_origins_of_the_network(
    database, tmp_path, monkeypatch
):
    import rasterio
    from rasterio.transform import from_origin
    from sqlalchemy.orm import sessionmaker

    import core.database
    from scripts.process_dem import process_dem

    rows, cols = np.indices((120, 120))
    dem = (200 - 0.5 * rows + 0.2 * abs(cols - 60)).astype("float32")
    path = tmp_path / "dem.tif"
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=120,
        width=120,
        count=1,
        dtype="float32",
        crs="EPSG:2180",
        transform=from_origin(500000.0, 600000.0, 5.0, 5.0),
        nodata=-9999.0,
    ) as target:
        target.write(dem, 1)
    lines = tmp_path / "hydro.gpkg"
    gpd.GeoDataFrame(
        {"NAZWA": ["Potok"]},
        geometry=[LineString([(500302.5, 599950), (500302.5, 599450)])],
        crs="EPSG:2180",
    ).to_file(lines, layer="OT_SWRS_L", driver="GPKG")
    monkeypatch.setattr(core.database, "get_db_session", sessionmaker(bind=database))

    process_dem(
        path,
        clear_existing=True,
        output_dir=tmp_path,
        burn_streams_path=lines,
        thresholds=[5000],
    )

    with Session(database) as db:
        streams, burned = _sums(db, "streams"), _sums(db, "bdot_streams")
        assert db.execute(text("SELECT count(*) FROM stream_network")).scalar_one() > 0
    assert len(streams) == 2
    assert burned == streams[1:]
