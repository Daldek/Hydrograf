"""The API of the browser tests on a synthetic catchment, as a bootstrap leaves it.

``build_data`` runs the DEM of the network tests (``tests.fixtures.pipeline_run``,
``river_network_dem``: a main river along column 85 with tributaries, here with a pit
dug for the depressions) through the pipeline into a private migrated database
(``tests.scratch_db``) and a temporary data root:

* the database: the stream networks and sub-catchments of ``THRESHOLDS_M2`` from
  ``process_dem``, the land cover and soil groups of ``land_cover_layout`` and
  ``soil_layout``, the BDOT10k lines along the main river (their flags matched as
  ``process_dem`` matches them), the depressions, and the sewer of
  ``tests/integration/test_sewer_pipeline.py`` (its Y of two inlets, a junction and an
  outlet, placed on this grid);
* FRONTEND_DATA_DIR: the DEM's image and, where GDAL's ``gdal2tiles.py`` is present, its
  tiles with their metadata; the depressions' image; and the BDOT10k lakes and streams
  and the soil groups as GeoJSON;
* FRONTEND_TILES_DIR: the streams' tiles and ``tiles_metadata.json`` of
  ``generate_tiles.py`` where tippecanoe is present.

``serve_site`` runs the API on them under uvicorn, with the admin key ``ADMIN_KEY``.
"""

import json
import shutil
import socket
import subprocess
import sys
import time
import urllib.request
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from typing import Any

import geopandas as gpd
import numpy as np
import rasterio
from pyproj import Transformer
from rasterio.transform import from_origin
from shapely.geometry import LineString, Point
from sqlalchemy import create_engine, text
from sqlalchemy.engine import Engine

from core import database
from core.db_bulk import update_stream_real_flags_all
from core.sewer_service import build_sewer_graph, insert_sewer_data
from core.sewer_topology import parse_sewer_topology
from scripts.bootstrap import HSG_MAP_TOLERANCE_M, export_bdot_geojson
from scripts.generate_dem_overlay import generate_overlay as dem_overlay
from scripts.generate_dem_tiles import generate_tiles as dem_tiles
from scripts.generate_depressions import (
    compute_depressions,
    generate_overlay,
    insert_depressions,
)
from scripts.process_dem import process_dem
from tests.conftest_db import environment_of
from tests.fixtures.pipeline_run import (
    NETWORK_CELL_M,
    NETWORK_SHAPE,
    NETWORK_X0,
    NETWORK_Y1,
    land_cover_layout,
    river_network_dem,
    soil_layout,
)
from tests.integration.test_sewer_pipeline import SEWER_NODES

BACKEND = Path(__file__).resolve().parents[2]
# The thresholds [m²] of the stream networks: 1000 is first drawn closer than the
# others (generate_tiles.THRESHOLD_MIN_ZOOM), 100 000 is the map's default
THRESHOLDS_M2 = (1_000, 10_000, 100_000)
# The pit of the depressions: (first row, end row), (first column, end column) of the
# cells dug PIT_DEPTH_M deep, on the eastern valley side north of T3 (row 75)
PIT_ROWS, PIT_COLS = (30, 34), (120, 124)
PIT_DEPTH_M = 8.0
MAIN_RIVER_COL = 85
# BDOT10k lines along the main river, (first row, last row) of the cells they join
BDOT_RIVER_ROWS = ((110, 170), (172, 230))
# A ditch (OT_SWRM_L) along row 190, east of the main river
BDOT_DITCH = ((190, 100), (190, 160))
ADMIN_KEY = "klucz-e2e-hydrografu"
_TO_WGS84 = Transformer.from_crs("EPSG:2180", "EPSG:4326", always_xy=True)
_READY_TIMEOUT_S = 180.0


def cell_xy(row: float, col: float) -> tuple[float, float]:
    """The centre of a cell of the DEM, EPSG:2180 [m]."""
    return (
        NETWORK_X0 + (col + 0.5) * NETWORK_CELL_M,
        NETWORK_Y1 - (row + 0.5) * NETWORK_CELL_M,
    )


def cell_lnglat(row: float, col: float) -> tuple[float, float]:
    """The centre of a cell of the DEM in degrees, (longitude, latitude)."""
    lng, lat = _TO_WGS84.transform(*cell_xy(row, col))
    return float(lng), float(lat)


def e2e_dem() -> np.ndarray:
    """The DEM of the network tests with the pit of the depressions dug in it."""
    dem = river_network_dem()
    dem[PIT_ROWS[0] : PIT_ROWS[1], PIT_COLS[0] : PIT_COLS[1]] -= PIT_DEPTH_M
    return dem


def _river_line(first_row: int, last_row: int) -> LineString:
    return LineString(
        [cell_xy(first_row, MAIN_RIVER_COL), cell_xy(last_row, MAIN_RIVER_COL)]
    )


def _grid_extent() -> tuple[float, float]:
    """Width and height of the grid [m]."""
    rows, cols = NETWORK_SHAPE
    return cols * NETWORK_CELL_M, rows * NETWORK_CELL_M


def _insert_layers(engine: Engine) -> None:
    """Insert the land cover, the soil groups and the BDOT10k lines."""
    width_m, height_m = _grid_extent()
    with engine.begin() as connection:
        for category, bdot_class, imperviousness, geometry in land_cover_layout(
            NETWORK_X0, NETWORK_Y1, width_m, height_m
        ):
            connection.execute(
                text(
                    "INSERT INTO land_cover (geom, category, imperviousness, "
                    "bdot_class) VALUES (ST_Multi(ST_GeomFromWKB(:geom, 2180)), "
                    ":category, :imperviousness, :bdot_class)"
                ),
                {
                    "geom": geometry.wkb,
                    "category": category,
                    "imperviousness": imperviousness,
                    "bdot_class": bdot_class,
                },
            )
        for group, geometry in soil_layout(NETWORK_X0, NETWORK_Y1, width_m, height_m):
            connection.execute(
                text(
                    "INSERT INTO soil_hsg (geom, hsg_group, area_m2, assumed) VALUES "
                    "(ST_Multi(ST_GeomFromWKB(:geom, 2180)), :group, :area_m2, false)"
                ),
                {"geom": geometry.wkb, "group": group, "area_m2": geometry.area},
            )
        for rows in BDOT_RIVER_ROWS:
            line = _river_line(*rows)
            connection.execute(
                text(
                    "INSERT INTO bdot_streams (geom, layer_type, length_m) VALUES "
                    "(ST_GeomFromWKB(:geom, 2180), 'SWRS', :length_m)"
                ),
                {"geom": line.wkb, "length_m": line.length},
            )


def _bdot_geojson(data_dir: Path, work_dir: Path) -> None:
    """``bdot_lakes.geojson`` and ``bdot_streams.geojson`` as a bootstrap exports them.

    The pond of the land cover is the lake; the BDOT10k lines along the main river
    are rivers (OT_SWRS_L) and a ditch (OT_SWRM_L) lies east of it.
    """
    width_m, height_m = _grid_extent()
    pond = next(
        geometry
        for category, _, _, geometry in land_cover_layout(
            NETWORK_X0, NETWORK_Y1, width_m, height_m
        )
        if category == "woda"
    )
    gpkg = work_dir / "bdot10k_hydro.gpkg"
    gpd.GeoDataFrame({"geometry": [pond]}, crs="EPSG:2180").to_file(
        gpkg, layer="OT_PTWP_A", driver="GPKG"
    )
    gpd.GeoDataFrame(
        {"geometry": [_river_line(*rows) for rows in BDOT_RIVER_ROWS]}, crs="EPSG:2180"
    ).to_file(gpkg, layer="OT_SWRS_L", driver="GPKG")
    gpd.GeoDataFrame(
        {"geometry": [LineString([cell_xy(*end) for end in BDOT_DITCH])]},
        crs="EPSG:2180",
    ).to_file(gpkg, layer="OT_SWRM_L", driver="GPKG")
    export_bdot_geojson(gpkg, data_dir)


def _hsg_geojson(engine: Engine, data_dir: Path) -> None:
    """``soil_hsg.geojson`` by the query of a bootstrap's step 6."""
    with engine.connect() as connection:
        rows = connection.execute(
            text(
                "SELECT hsg_group, ST_AsGeoJSON(ST_Transform("
                "ST_SimplifyPreserveTopology(geom, :tolerance), 4326), 6) "
                "AS geojson, area_m2 FROM soil_hsg"
            ),
            {"tolerance": HSG_MAP_TOLERANCE_M},
        ).fetchall()
    features = [
        {
            "type": "Feature",
            "geometry": json.loads(row.geojson),
            "properties": {
                "hsg_group": row.hsg_group,
                "area_m2": round(row.area_m2, 1),
            },
        }
        for row in rows
    ]
    (data_dir / "soil_hsg.geojson").write_text(
        json.dumps({"type": "FeatureCollection", "features": features}),
        encoding="utf-8",
    )


def _insert_sewer() -> None:
    """The Y of ``test_sewer_pipeline.py``: two inlets, a junction and an outlet."""
    roles = {"inlet_a": "inlet", "inlet_b": "inlet", "junction": "junction"}
    downstream = {"inlet_a": "junction", "inlet_b": "junction", "junction": "outlet"}
    names = list(SEWER_NODES)
    points = gpd.GeoDataFrame(
        {
            "id": names,
            "role": [roles.get(name, "outlet") for name in names],
            "downstream_id": [downstream.get(name) for name in names],
            "geometry": [Point(cell_xy(*SEWER_NODES[name])) for name in names],
        },
        crs="EPSG:2180",
    )
    topology = parse_sewer_topology(
        points,
        None,
        {"node_id": "id", "node_role": "role", "downstream_id": "downstream_id"},
        {"inlet": "inlet", "outlet": "outlet", "junction": "junction"},
    )
    graph = build_sewer_graph(topology)
    with database.get_db_session() as db:
        insert_sewer_data(graph, db, source_file="e2e")
        db.commit()


@contextmanager
def _bound_database(url: str) -> Iterator[Engine]:
    """Bind ``core.database`` to the database ``url`` for the pipeline here."""
    bound = create_engine(url)
    previous_engine = database._engine
    previous_bind = database.SessionLocal.kw.get("bind")
    database._engine = bound
    database.SessionLocal.configure(bind=bound)
    try:
        yield bound
    finally:
        database._engine = previous_engine
        database.SessionLocal.configure(bind=previous_bind)
        bound.dispose()


def build_data(url: str, root: Path) -> dict[str, Any] | None:
    """Run the pipeline into the database ``url`` and the data root ``root``.

    Returns ``tiles_metadata.json`` of the streams' tiles, or None without tippecanoe.
    """
    nmt_dir = root / "nmt"
    data_dir = root / "frontend-data"
    tiles_dir = root / "frontend-tiles"
    for directory in (nmt_dir, data_dir, tiles_dir, root / "data", root / "state"):
        directory.mkdir(parents=True, exist_ok=True)
    dem = e2e_dem()
    dem_path = nmt_dir / "dem_mosaic.tif"
    with rasterio.open(
        dem_path,
        "w",
        driver="GTiff",
        height=dem.shape[0],
        width=dem.shape[1],
        count=1,
        dtype="float32",
        crs="EPSG:2180",
        transform=from_origin(NETWORK_X0, NETWORK_Y1, NETWORK_CELL_M, NETWORK_CELL_M),
        nodata=-9999.0,
    ) as dst:
        dst.write(dem, 1)

    with _bound_database(url) as engine:
        _insert_layers(engine)
        process_dem(
            dem_path,
            save_intermediates=True,
            output_dir=nmt_dir,
            clear_existing=True,
            thresholds=list(THRESHOLDS_M2),
        )
        with database.get_db_session() as db:
            update_stream_real_flags_all(db, list(THRESHOLDS_M2))
        scan = compute_depressions(
            str(nmt_dir / "dem_mosaic_01_dem.tif"),
            str(nmt_dir / "dem_mosaic_02_filled.tif"),
        )
        with database.get_db_session() as db:
            insert_depressions(db, scan)
        generate_overlay(
            scan.overview,
            str(data_dir / "depressions.png"),
            str(data_dir / "depressions.json"),
        )
        _insert_sewer()
        _hsg_geojson(engine, data_dir)

    dem_overlay(
        input_path=str(dem_path),
        output_png=str(data_dir / "dem.png"),
        output_meta=str(data_dir / "dem.json"),
        source_crs="EPSG:2180",
    )
    if shutil.which("gdal2tiles.py"):
        dem_tiles(
            input_path=str(dem_path),
            output_dir=str(data_dir / "dem_tiles"),
            output_meta=str(data_dir / "dem_tiles.json"),
            source_crs="EPSG:2180",
            min_zoom=8,
            max_zoom=16,
            processes=1,
            work_dir=str(nmt_dir),
        )
    _bdot_geojson(data_dir, nmt_dir)

    if not shutil.which("tippecanoe"):
        return None
    with environment_of(url) as environment:
        subprocess.run(
            [
                sys.executable,
                "-m",
                "scripts.generate_tiles",
                "--output-dir",
                str(tiles_dir),
            ],
            cwd=BACKEND,
            env=environment,
            check=True,
            capture_output=True,
            text=True,
        )
    meta: dict[str, Any] = json.loads(
        (tiles_dir / "tiles_metadata.json").read_text(encoding="utf-8")
    )
    return meta


def _free_port() -> int:
    with socket.socket() as probe:
        probe.bind(("127.0.0.1", 0))
        port: int = probe.getsockname()[1]
        return port


@contextmanager
def serve_site(url: str, root: Path) -> Iterator[str]:
    """Run the API on the database ``url`` and the data root; yield its address."""
    port = _free_port()
    log_path = root / "uvicorn.log"
    key_path = root / "admin.key"
    key_path.touch(mode=0o600)
    key_path.write_text(ADMIN_KEY, encoding="utf-8")
    settings = {
        "DEM_DIR": str(root / "nmt"),
        "FRONTEND_DATA_DIR": str(root / "frontend-data"),
        "FRONTEND_TILES_DIR": str(root / "frontend-tiles"),
        "HYDROGRAF_DATA_DIR": str(root / "data"),
        "HYDROGRAF_STATE_DIR": str(root / "state"),
        "HYDROGRAF_ADMIN_API_KEY_FILE": str(key_path),
        "HYDROGRAF_REQUEST_LIMIT": "1000000",
        "HYDROGRAF_SEWER_PUBLIC": "true",
        "HYDROGRAF_GUI": "",
        "NOGAT_CONFIG": "",
        "PYTHONUNBUFFERED": "1",
    }
    base = f"http://127.0.0.1:{port}"
    with environment_of(url) as environment, open(log_path, "wb") as log:
        process = subprocess.Popen(
            [
                sys.executable,
                "-m",
                "uvicorn",
                "api.main:app",
                "--host",
                "127.0.0.1",
                "--port",
                str(port),
                "--no-proxy-headers",
                "--no-access-log",
            ],
            cwd=BACKEND,
            env={**environment, **settings},
            stdout=log,
            stderr=subprocess.STDOUT,
        )
        try:
            _wait_ready(base, process, log_path)
            yield base
        finally:
            process.terminate()
            try:
                process.wait(timeout=15)
            except subprocess.TimeoutExpired:
                process.kill()
                process.wait()


def _wait_ready(base: str, process: subprocess.Popen[bytes], log_path: Path) -> None:
    """Wait for the API's health."""
    deadline = time.monotonic() + _READY_TIMEOUT_S
    while process.poll() is None and time.monotonic() < deadline:
        try:
            with urllib.request.urlopen(f"{base}/health", timeout=10):
                return
        except OSError:
            time.sleep(0.2)
    raise RuntimeError(
        f"the API is not ready (exit {process.returncode}):\n"
        + log_path.read_text(encoding="utf-8", errors="replace")[-4000:]
    )
