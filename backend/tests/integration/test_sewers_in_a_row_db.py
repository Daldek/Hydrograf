"""The upstream areas a run stores when the water of one sewer enters the next."""

from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import pytest
import rasterio
from rasterio.transform import from_origin
from shapely.geometry import Point
from sqlalchemy import create_engine, text
from sqlalchemy.orm import sessionmaker

import core.database
from scripts.process_dem import process_dem
from tests.conftest_db import requires_db
from tests.scratch_db import scratch_database

CELLS, CELL_M, AXIS = 120, 5.0, 60
WEST, NORTH = 500_000.0, 600_000.0


@requires_db
@pytest.mark.db
def test_the_stream_below_two_sewers_drains_what_it_did_without_them(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Both sewers lie on the axis of a valley: the first ends above the second."""
    rows, cols = np.indices((CELLS, CELLS))
    dem = (200 - 0.1 * rows + 0.5 * abs(cols - AXIS)).astype("float32")
    path = tmp_path / "dem.tif"
    with rasterio.open(
        path,
        "w",
        driver="GTiff",
        height=CELLS,
        width=CELLS,
        count=1,
        dtype="float32",
        crs="EPSG:2180",
        transform=from_origin(WEST, NORTH, CELL_M, CELL_M),
        nodata=-9999.0,
    ) as target:
        target.write(dem, 1)
    # The lower sewer comes first in the file
    nodes = [
        ("in2", "inlet", "out2", 80),
        ("out2", "outlet", None, 90),
        ("in1", "inlet", "out1", 40),
        ("out1", "outlet", None, 50),
    ]
    sewers = tmp_path / "sewers.gpkg"
    gpd.GeoDataFrame(
        [(code, role, below) for code, role, below, _ in nodes],
        columns=["id", "role", "downstream_id"],
        geometry=[
            Point(WEST + (AXIS + 0.5) * CELL_M, NORTH - (row + 0.5) * CELL_M)
            for *_, row in nodes
        ],
        crs="EPSG:2180",
    ).to_file(sewers, driver="GPKG")

    sewer = {
        "enabled": True,
        "source": {"path": str(sewers)},
        "field_mapping": {
            "node_id": "id",
            "node_role": "role",
            "downstream_id": "downstream_id",
        },
    }

    with scratch_database() as url:
        engine = create_engine(url)
        monkeypatch.setattr(core.database, "get_db_session", sessionmaker(bind=engine))

        def largest_area_km2(config: dict[str, Any] | None) -> float:
            process_dem(
                path,
                output_dir=tmp_path,
                clear_existing=True,
                thresholds=[5000],
                sewer_config=config,
            )
            with engine.connect() as db:
                query = "SELECT max(upstream_area_km2) FROM stream_network"
                return float(db.execute(text(query)).scalar_one())

        on_the_ground = largest_area_km2(None)
        through_the_sewers = largest_area_km2({"sewer": sewer})
        engine.dispose()

    # Without the two cells of the inlets themselves
    assert through_the_sewers == pytest.approx(on_the_ground, rel=0.001)
