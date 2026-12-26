"""
One-command bootstrap for the Hydrograf hydrological hub.

Downloads NMT, processes DEM, imports land cover and soil groups, generates
overlays, and starts the full stack — all from a single command.

Usage:
    cd backend

    # By bounding box (WGS84)
    python -m scripts.bootstrap --bbox "20.8,52.1,21.2,52.4"

    # By sheet codes
    python -m scripts.bootstrap --sheet N-34-131-C-c-2-1,N-34-131-C-c-2-2

    # From a closed set of an Archiwista project (ADR-067): nothing is downloaded
    python -m scripts.bootstrap --project /srv/projects/kaczawa --set "Hydrograf 2020"

    # The plan alone (with --project: after every check)
    python -m scripts.bootstrap --bbox "20.8,52.1,21.2,52.4" --check

    # Leave out optional steps
    python -m scripts.bootstrap --bbox "20.8,52.1,21.2,52.4" \
        --no-depressions --no-tiles

With HYDROGRAF_KARTOGRAF_ROOT set (a Kartograf store that Archiwista writes and
Hydrograf only reads) only --project and --set are allowed: --bbox, --sheet and
--geometry would download, and are refused (exit 12, forbidden). A refusal
ends with the error document hydrograf-error/1 as the last line of standard error
and the exit code of the Nogat registry.
"""

import argparse
import json
import logging
import os
import subprocess
import sys
import tempfile
import time
from collections.abc import Sequence
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from shapely.geometry import box
from shapely.geometry.base import BaseGeometry
from shapely.ops import unary_union

from core.active_run import active_run_raster
from core.cn_tables import HSG_GROUPS
from core.data_origins import copy_origins, file_origins, record_origins
from core.data_sources import BDOT10K, NMT, SOILGRIDS
from core.errors import NoDataError
from core.height_systems import NMT_VERTICAL_CRS
from scripts._cli import (
    Parser,
    Remark,
    Result,
    on_path,
    program_missing,
    refused,
    require_path,
    run,
    run_program,
    tr,
)
from scripts._options import add_scale, add_units_options, add_waterbodies
from scripts.write_instance_info import (
    build_instance_info,
    data_sources,
    merged_sources,
    read_sources,
    resolution_m,
    write_instance_info,
)
from utils.kartograf_set import SHEET_SCALE, SetInputs, nmt_segment, set_inputs
from utils.kartograf_store import (
    DEFAULT_HSG_DEPTH_RULE,
    HSG_DEPTH_RULES,
    SHEET_SYSTEM,
    describe_error,
    download_bdot10k,
    metadata_cache_path,
    open_metadata_cache,
    private_store_dir,
    refuse_shared_store,
    store_dir,
)
from utils.nmt_coverage import (
    area_2180,
    check_nmt_coverage,
    sheet_frame,
    sheets_bbox_2180,
)
from utils.soil_groups import CELL_M, SoilPiece, soil_polygons

logger = logging.getLogger(__name__)

# Directories — derive BACKEND_DIR from __file__ so it works both
# in dev (Hydrograf/backend/scripts/bootstrap.py) and Docker (/app/scripts/bootstrap.py)
BACKEND_DIR = Path(__file__).resolve().parent.parent
PROJECT_ROOT = BACKEND_DIR.parent
INSTANCE_DIR = PROJECT_ROOT / "instance"
DEFAULT_DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_CACHE_DIR = PROJECT_ROOT / "cache"
# <output>/bootstrap_set.json: the set of an Archiwista project that a run took its
# Kartograf data from (ADR-067), written when the run starts and completed when it
# ends. A run without a set removes it, so no data is credited to a set it did not
# come from.
SET_RECORD_NAME = "bootstrap_set.json"
SET_RECORD_SCHEMA = "hydrograf-bootstrap-set/1"

# The map layer of the soil groups (instance/data/soil_hsg.geojson) simplifies the
# polygons by 5 m and writes 6 decimal digits (about 0.1 m): the wetlands (ADR-078)
# bring the outlines of BDOT10k into soil_hsg, which made the layer of h07 14.7 MB
# instead of 0.3 MB. The table keeps the exact polygons.
HSG_MAP_TOLERANCE_M = 5.0

# Status symbols
SYM_DONE = "\u2713"  # checkmark
SYM_ACTIVE = "\u25cf"  # bullet
SYM_FAIL = "\u2717"  # cross
SYM_SKIP = "\u2013"  # en-dash

# The pipeline's steps, 1 to 9: the id of the JSON document, the Polish and the
# English name
STEPS = (
    ("infra", "Infrastruktura", "Infrastructure"),
    ("nmt", "Pobieranie NMT", "NMT download"),
    ("dem", "Przetwarzanie NMT", "NMT processing"),
    ("landcover", "Pokrycie terenu", "Land cover"),
    ("hsg", "Dane glebowe HSG", "Soil groups HSG"),
    ("depressions", "Zagłębienia terenu", "Depressions"),
    ("tiles", "Kafelki MVT", "MVT tiles"),
    ("overlays", "Obrazy PNG", "PNG images"),
    ("serve", "Uruchomienie serwera", "Start of the server"),
)

TOTAL_STEPS = len(STEPS)

DEFAULT_CONFIG_FILE = "config.yaml"


def step_name(step: int) -> str:
    """Return the name of a step in the language of the run."""
    _, pl, en = STEPS[step - 1]
    return tr(pl, en)


class StepTracker:
    """Track pipeline step statuses and timings."""

    def __init__(self, total: int, skipped: set[int]):
        self.total = total
        self.statuses: list[str | None] = [None] * total  # None=pending
        self.details: list[str] = [""] * total
        self.timings: list[float] = [0.0] * total
        self.errors: list[str] = []
        self.failure: Exception | None = None  # what stopped the run
        for s in skipped:
            self.statuses[s - 1] = "skip"

    def start(self, step: int) -> float:
        """Mark the step as running and return its start time."""
        self.statuses[step - 1] = "active"
        print(self.line(step), flush=True)
        return time.time()

    def done(self, step: int, t0: float, detail: str = ""):
        """Mark the step as done, with an optional detail."""
        self.timings[step - 1] = time.time() - t0
        self.statuses[step - 1] = "done"
        self.details[step - 1] = detail
        print(self.line(step), flush=True)

    def fail(
        self, step: int, t0: float, error: str, *, failure: Exception | None = None
    ):
        """Mark the step as failed; a ``failure`` stops the run."""
        self.failure = failure
        self.timings[step - 1] = time.time() - t0
        self.statuses[step - 1] = "fail"
        self.details[step - 1] = error
        self.errors.append(f"[{step}/{self.total}] {step_name(step)}: {error}")
        print(self.line(step), flush=True)

    def is_skipped(self, step: int) -> bool:
        """Return whether the step was skipped."""
        return self.statuses[step - 1] == "skip"

    def line(self, step: int) -> str:
        """Return the line of a step: its number, name and outcome (AGI-3.18)."""
        detail = self.details[step - 1]
        symbol, suffix = {
            "done": (SYM_DONE, f"{detail:<40s} {self.timings[step - 1]:>6.1f}s"),
            "active": (SYM_ACTIVE, "..."),
            "fail": (SYM_FAIL, detail),
            "skip": (SYM_SKIP, tr("pominięty", "left out")),
            None: (" ", ""),
        }[self.statuses[step - 1]]
        return f"[{step}/{self.total}] {symbol} {step_name(step):<22s} {suffix}"

    def lines(self) -> list[str]:
        """Return the lines of all steps."""
        return [self.line(step) for step in range(1, self.total + 1)]


def parse_bbox(bbox_str: str) -> tuple[float, float, float, float]:
    """Parse 'min_lon,min_lat,max_lon,max_lat' string."""
    parts = [float(x.strip()) for x in bbox_str.split(",")]
    if len(parts) != 4:
        raise ValueError(
            f"bbox takes 4 values (min_lon,min_lat,max_lon,max_lat), not {len(parts)}"
        )
    min_lon, min_lat, max_lon, max_lat = parts
    if not min_lon < max_lon:
        raise ValueError(f"bbox: min_lon ({min_lon}) is not below max_lon ({max_lon})")
    if not min_lat < max_lat:
        raise ValueError(f"bbox: min_lat ({min_lat}) is not below max_lat ({max_lat})")
    return tuple(parts)  # type: ignore[return-value]


def sheets_to_bbox(sheets: list[str]) -> tuple[float, float, float, float]:
    """Compute bounding box (WGS84) from list of sheet codes via Kartograf."""
    from pyproj import Transformer

    t = Transformer.from_crs("EPSG:2180", "EPSG:4326", always_xy=True)

    min_x, min_y, max_x, max_y = sheets_bbox_2180(sheets)
    lon_min, lat_min = t.transform(min_x, min_y)
    lon_max, lat_max = t.transform(max_x, max_y)
    return (lon_min, lat_min, lon_max, lat_max)


def resolve_sheets(
    bbox: tuple[float, float, float, float] | None,
    sheets: list[str] | None,
    scale: str,
) -> tuple[list[str], tuple[float, float, float, float]]:
    """Resolve sheets and bbox from CLI arguments."""
    from kartograf import BBox, find_sheets_for_bbox

    if sheets:
        resolved_bbox = sheets_to_bbox(sheets)
        return sheets, resolved_bbox

    assert bbox is not None
    min_lon, min_lat, max_lon, max_lat = bbox
    kartograf_bbox = BBox(
        min_x=min_lon,
        min_y=min_lat,
        max_x=max_lon,
        max_y=max_lat,
        crs="EPSG:4326",
    )
    resolved_sheets = find_sheets_for_bbox(
        kartograf_bbox, scale, sheet_system=SHEET_SYSTEM
    )
    return resolved_sheets, bbox


def resolve_boundary_file(
    boundary_file: Path,
    scale: str,
    layer: str | None = None,
) -> tuple[list[str], tuple[float, float, float, float]]:
    """Load boundary file, resolve NMT sheets and bbox."""
    from kartograf import BBox, find_sheets_for_bbox, find_sheets_for_geometry

    from core.boundary import (
        boundary_to_bbox_2180,
        boundary_to_bbox_wgs84,
        load_boundary,
    )

    geom = load_boundary(boundary_file, layer=layer)
    bbox = boundary_to_bbox_wgs84(geom)

    # Kartograf's find_sheets_for_geometry only supports .shp/.gpkg.
    # For other formats (GeoJSON, etc.) fall back to bbox-based lookup.
    ext = boundary_file.suffix.lower()
    if ext in (".shp", ".gpkg"):
        sheets = find_sheets_for_geometry(
            boundary_file, target_scale=scale, layer=layer, sheet_system=SHEET_SYSTEM
        )
    else:
        bbox_2180 = boundary_to_bbox_2180(geom)
        kartograf_bbox = BBox(
            min_x=bbox_2180[0],
            min_y=bbox_2180[1],
            max_x=bbox_2180[2],
            max_y=bbox_2180[3],
            crs="EPSG:2180",
        )
        sheets = find_sheets_for_bbox(kartograf_bbox, scale, sheet_system=SHEET_SYSTEM)

    return sheets, bbox


def header(
    bbox: tuple[float, float, float, float],
    sheets: list[str],
    port: int,
    boundary_file: Path | None = None,
    inputs: SetInputs | None = None,
) -> str:
    """Return what a run is about: its area, sheets and port."""
    min_lon, min_lat, max_lon, max_lat = bbox
    area = (
        f"{min_lon:.3f}\u00b0E\u2013{max_lon:.3f}\u00b0E, "
        f"{min_lat:.3f}\u00b0N\u2013{max_lat:.3f}\u00b0N"
    )
    source = ""
    if boundary_file is not None:
        source = f"  {tr('Plik granicy', 'Boundary file')}: {boundary_file}\n"
    if inputs is not None:
        source = (
            f"  {tr('Projekt', 'Project')}: {inputs.project.name} "
            f"({inputs.project.directory})\n"
            f"  {tr('Zestaw', 'Set')}: {inputs.pin_set.name}\n"
        )
    return (
        f"Hydrograf Bootstrap\n"
        f"{source}"
        f"  {tr('Obszar', 'Area')}: {area}\n"
        f"  {tr('Arkusze', 'Sheets')}: {len(sheets)}\n"
        f"  Port: {port}\n"
    )


def update_env_file(key: str, value: str):
    """Add or update a key in the root .env file."""
    env_path = PROJECT_ROOT / ".env"
    lines: list[str] = []
    found = False

    if env_path.exists():
        lines = env_path.read_text().splitlines()
        for i, line in enumerate(lines):
            if line.startswith(f"{key}="):
                lines[i] = f"{key}={value}"
                found = True
                break

    if not found:
        lines.append(f"{key}={value}")

    env_path.write_text("\n".join(lines) + "\n")


def wait_for_health(url: str, timeout: int = 30, interval: float = 2.0) -> bool:
    """Poll a health endpoint until it responds 200."""
    import urllib.error
    import urllib.request

    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            resp = urllib.request.urlopen(url, timeout=5)
            if resp.status == 200:
                return True
        except (urllib.error.URLError, OSError):
            pass
        time.sleep(interval)
    return False


# ---------------------------------------------------------------------------
# Step implementations
# ---------------------------------------------------------------------------


def step_infra() -> str:
    """Step 1: Infrastructure — .venv, Docker DB, Alembic."""
    details = []

    # 1a. Check/create .venv from the lock (DEV-6.2, DEV-6.3)
    venv_python = BACKEND_DIR / ".venv" / "bin" / "python"

    if not venv_python.exists():
        logger.info("Creating .venv...")
        run_program(["uv", "sync", "--locked"], cwd=BACKEND_DIR)
        details.append(tr(".venv utworzony", ".venv created"))
    else:
        details.append(".venv OK")

    # 1b. Docker DB
    if on_path("docker") is None:
        raise program_missing("docker")
    result = subprocess.run(
        ["docker", "compose", "ps", "--status", "running", "--format", "{{.Name}}"],
        capture_output=True,
        text=True,
        cwd=str(PROJECT_ROOT),
    )
    running = result.stdout.strip()
    running_containers = running.split("\n") if running else []

    if "hydro_db" not in running_containers:
        logger.info("Starting the database...")
        run_program(["docker", "compose", "up", "-d", "db"], cwd=PROJECT_ROOT)
        # Wait for PostgreSQL to accept connections
        logger.info("Waiting for PostgreSQL...")
        deadline = time.time() + 60
        while time.time() < deadline:
            ready = subprocess.run(
                [
                    "docker",
                    "compose",
                    "exec",
                    "db",
                    "pg_isready",
                    "-U",
                    "hydro_user",
                ],
                capture_output=True,
                text=True,
                cwd=str(PROJECT_ROOT),
            )
            if ready.returncode == 0:
                break
            time.sleep(2)
        else:
            raise RuntimeError("the database did not start in 60 s")
        details.append(tr("baza uruchomiona", "database started"))
    else:
        details.append(tr("baza OK", "database OK"))

    # 1c. Alembic migrations
    logger.info("Running the migrations...")
    run_program([str(venv_python), "-m", "alembic", "upgrade", "head"], cwd=BACKEND_DIR)
    details.append(tr("migracje OK", "migrations OK"))

    return ", ".join(details)


def step_download_nmt(
    sheets: list[str],
    cache_dir: Path,
    resolution: str = "5m",
) -> tuple[list[Path], str]:
    """Step 2: Download NMT sheets via Kartograf.

    The sheets go into the private Kartograf store of the pipeline,
    ``<cache_dir>/kartograf`` (ADR-061): the standard path of a sheet is
    ``<store>/nmt/pl_1992_<res>_evrf2007/<hierarchy>/<sheet>.asc`` (a hard link to the
    newest flight) and the versions are below ``versions/``. The metadata cache is
    ``cache_dir/kartograf_meta.db``.
    Raises ForbiddenError while HYDROGRAF_KARTOGRAF_ROOT names a shared store, which
    Hydrograf only reads (ADR-067), and NmtDownloadError on any transport failure
    (full sheet list).
    """
    sys.path.insert(0, str(BACKEND_DIR))
    from scripts.download_dem import download_sheets

    if not sheets:
        raise ValueError("the list of NMT sheets is empty")

    report = download_sheets(
        sheets,
        private_store_dir(cache_dir),
        metadata_cache_path(cache_dir),
        skip_existing=True,
        resolution=resolution,
    )

    detail = f"{len(report.paths)}/{len(sheets)} {tr('arkuszy', 'sheets')}"
    if missing := len(report.no_coverage):
        detail += tr(f", {missing} bez pokrycia", f", {missing} without coverage")
    if unverified := len(report.unverified):
        detail += tr(f", {unverified} niezweryfikowanych", f", {unverified} unverified")

    return report.paths, detail


def step_set_nmt(inputs: SetInputs) -> tuple[list[Path], str]:
    """Step 2 from a set: the pinned sheets, by their version paths (ADR-067).

    Nothing is downloaded: every sheet of the set's NMT segment was checked with its
    SHA-256 before step 1, and a version path never changes.
    """
    files = list(inputs.sheets.values())
    count = f"{len(files)}/{len(files)}"
    return files, tr(f"{count} arkuszy z zestawu", f"{count} sheets of the set")


def _merged_hydro(packages: list[Path], output_path: Path) -> Path | None:
    """Merge the hydro layers of the BDOT10k packages, or reuse their earlier merge.

    The merge is kept with the list of its packages (path, size, mtime) beside it
    and reused while that list is the same: a new merge is a new file, and a run by
    PGW units is resumed only with the very files it began with.
    """
    from scripts.download_landcover import merge_hydro_gpkgs

    sources = []
    for package in sorted(path.resolve() for path in packages):
        stat = package.stat()
        sources.append(
            {"path": str(package), "size": stat.st_size, "mtime_ns": stat.st_mtime_ns}
        )
    record = output_path.with_name(f"{output_path.stem}.sources.json")
    if output_path.is_file() and record.is_file():
        try:
            if json.loads(record.read_text(encoding="utf-8")) == sources:
                logger.info("Reusing %s: the same BDOT10k packages", output_path)
                return output_path
        except ValueError:
            pass
    record.unlink(missing_ok=True)
    merged = merge_hydro_gpkgs(packages, output_path)
    if merged == output_path:
        record.write_text(json.dumps(sources, indent=2) + "\n", encoding="utf-8")
    return merged


def _record(used: dict[str, set[Path]] | None, product: str, files: Any) -> None:
    """Note the provider files of a product that a step used (instance.json sources)."""
    if used is not None:
        used.setdefault(product, set()).update(Path(f) for f in files)


def step_process_dem(
    downloaded_files: list[Path],
    output_dir: Path,
    cache_dir: Path,
    waterbody_mode: str = "none",
    waterbody_min_area_m2: float | None = None,
    sewer_config: dict[str, Any] | None = None,
    bdot10k: dict[str, Path] | None = None,
    stream_burning: str = "all",
    units_path: Path | None = None,
    units_area: tuple[Path, str | None] | None = None,
    units_scratch_dir: Path | None = None,
    units_catchments: tuple[Path, str | None, str] | None = None,
    units_resume: bool = True,
    resolution: str = "5m",
    fill_enclosed_nodata: bool = False,
    used: dict[str, set[Path]] | None = None,
) -> tuple[dict[str, Any], str, tuple[float, float, float, float]]:
    """Step 3: Process DEM — mosaic VRT + stream burning + hydrological analysis.

    ``bdot10k`` (TERYT to package) are the BDOT10k packages of a set (ADR-067); without
    it the packages of the mosaic's counties are downloaded. ``stream_burning``
    (``dem.stream_burning`` of the configuration) selects the burned streams and
    ``fill_enclosed_nodata`` (``dem.fill_enclosed_nodata``) interpolates the nodata
    that the mosaic encloses before the fill. With ``units_path`` (the PGW
    GeoPackage) the mosaic is processed by PGW units
    (ADR-071), the owners clipped to ``units_area``, the file and the layer of the
    analysis area, and grouped from ``units_catchments`` (file, layer, key field)
    when given; ``units_scratch_dir`` holds the scratch of the run and
    ``units_resume`` resumes a stopped run of the same inputs. The
    mosaic has the cells of the ``resolution`` sheets: finer sheets are averaged
    onto their grid first (``utils.raster_utils.align_to_cellsize``). ``used``
    gathers the NMT sheets and the BDOT10k packages of the burned streams.
    """
    sys.path.insert(0, str(BACKEND_DIR))
    from core.constants import PIPELINE_THRESHOLDS_M2
    from core.height_systems import heights_crs, sheets_vertical_crs
    from scripts.process_dem import process_dem
    from utils.raster_utils import (
        align_to_cellsize,
        create_vrt_mosaic,
        in_precedence,
        normalize_crs,
    )

    nmt_dir = output_dir / "nmt"
    nmt_dir.mkdir(parents=True, exist_ok=True)

    # Exactly the sheets returned by step 2 (standard paths, or the version paths
    # of a set) — never a directory scan: the store keeps every version of a sheet
    # under versions/ (and full_sheet/ links), and other resolutions may sit in it.
    nmt_files = in_precedence(set(downloaded_files))

    # Reproject PUWG 2000 files to EPSG:2180 before mosaicking
    normalized_files = normalize_crs(nmt_files, nmt_dir / "reprojected")
    # A 5 m set can hold 1 m sheets: the mosaic keeps the cells of the 5 m sheets
    aligned_files = align_to_cellsize(
        normalized_files, nmt_dir / "aligned", float(resolution.removesuffix("m"))
    )

    mosaic_path = create_vrt_mosaic(
        input_files=aligned_files,
        output_vrt=nmt_dir / "dem_mosaic.vrt",
        target_crs=heights_crs(sheets_vertical_crs(nmt_files)),
    )

    # Download & merge hydro BDOT10k for stream burning.
    # Use the ACTUAL mosaic extent (not the user bbox) for the counties,
    # because NMT sheets extend beyond the bbox and the DEM analysis covers
    # the full mosaic area — BDOT must match.
    burn_path = None
    burned_from: list[Path] = []
    try:
        import rasterio
        from kartograf import BBox

        with rasterio.open(mosaic_path) as src:
            mosaic_bounds = src.bounds  # (left, bottom, right, top) in EPSG:2180
        mosaic_bbox_2180 = (
            mosaic_bounds.left,
            mosaic_bounds.bottom,
            mosaic_bounds.right,
            mosaic_bounds.top,
        )
        logger.info(
            f"Mosaic extent for BDOT10k: "
            f"({mosaic_bbox_2180[0]:.0f}, {mosaic_bbox_2180[1]:.0f}, "
            f"{mosaic_bbox_2180[2]:.0f}, {mosaic_bbox_2180[3]:.0f})"
        )
        bdot_paths = (
            bdot10k
            if bdot10k is not None
            else download_bdot10k(
                cache_dir, bbox=BBox(*mosaic_bbox_2180, crs="EPSG:2180")
            )
        )

        if bdot_paths:
            hydro_out_dir = output_dir / "hydro"
            hydro_out_dir.mkdir(parents=True, exist_ok=True)
            burn_path = _merged_hydro(
                list(bdot_paths.values()), hydro_out_dir / "hydro_merged.gpkg"
            )
            if burn_path:
                burned_from = list(bdot_paths.values())
                _record(used, BDOT10K, burned_from)
    except Exception as e:
        logger.warning(
            f"Hydro download/merge failed, proceeding without burning: "
            f"{describe_error(e)}"
        )
        burn_path = None

    # Export BDOT10k to GeoJSON for the map
    if burn_path:
        try:
            frontend_data = INSTANCE_DIR / "data"
            frontend_data.mkdir(parents=True, exist_ok=True)
            bdot_result = export_bdot_geojson(
                burn_path, frontend_data, clip_bbox_2180=mosaic_bbox_2180
            )
            logger.info(f"BDOT10k GeoJSON exported: {bdot_result}")
        except Exception as e:
            logger.warning(f"BDOT10k GeoJSON export failed: {e}")

    stats = process_dem(
        input_path=mosaic_path,
        clear_existing=True,
        save_intermediates=True,
        output_dir=nmt_dir,
        thresholds=list(PIPELINE_THRESHOLDS_M2),
        burn_streams_path=burn_path,
        stream_burning=stream_burning,
        # hydro_resolution_m not needed when NMT downloaded at 5m resolution
        waterbody_mode=waterbody_mode,
        waterbody_min_area_m2=waterbody_min_area_m2,
        sewer_config=sewer_config,
        units_path=units_path,
        units_area_path=units_area[0] if units_area else None,
        units_area_layer=units_area[1] if units_area else None,
        units_catchments_path=units_catchments[0] if units_catchments else None,
        units_catchments_layer=units_catchments[1] if units_catchments else None,
        units_catchments_key=units_catchments[2] if units_catchments else "ID_HYD_10",
        units_scratch_dir=units_scratch_dir,
        units_resume=units_resume,
        fill_enclosed_nodata=fill_enclosed_nodata,
        made_from=nmt_files,
        burned_from=burned_from,
    )
    _record(used, NMT, nmt_files)

    cells = stats.get("valid_cells", 0)
    streams = stats.get("stream_segments", 0)
    burn_info = (
        f", burn={burn_path.name} ({stream_burning})"
        if burn_path
        else tr(", bez wypalania cieków BDOT10k", ", no BDOT10k streams burned")
    )
    if fill_enclosed_nodata:
        burn_info += (
            f", enclosed nodata filled ({stats.get('enclosed_nodata_cells', 0)} cells)"
        )
    detail = f"{cells:,} cells, {streams} segments{burn_info}"

    return stats, detail, mosaic_bbox_2180


def _bdot10k_packages(
    sheets: list[str],
    cache_dir: Path,
    mosaic_bbox_2180: tuple[float, float, float, float] | None,
    bdot10k: dict[str, Path] | None,
) -> dict[str, Path]:
    """Return the BDOT10k packages of the area by TERYT (steps 4 and 5).

    ``bdot10k`` (TERYT to package) are the packages of a set (ADR-067), used without a
    download. Otherwise the counties of the area (the mosaic of step 3, else the
    sheets) come from Kartograf with their packages: a package that step 3 stored is
    local and not requested again, one that failed there is tried again.
    """
    from kartograf import BBox

    if bdot10k is not None:
        return bdot10k
    bbox_2180 = mosaic_bbox_2180 or sheets_bbox_2180(sheets)
    return download_bdot10k(cache_dir, bbox=BBox(*bbox_2180, crs="EPSG:2180"))


def step_landcover(
    sheets: list[str],
    output_dir: Path,
    cache_dir: Path,
    mosaic_bbox_2180: tuple[float, float, float, float] | None = None,
    bdot10k: dict[str, Path] | None = None,
    used: dict[str, set[Path]] | None = None,
) -> str:
    """Step 4: Download and import land cover data (per county).

    The packages are those of ``_bdot10k_packages``: of a set (``bdot10k``), else of
    the counties of the area; ``used`` gathers those imported.
    """
    sys.path.insert(0, str(BACKEND_DIR))
    from scripts.import_landcover import import_landcover

    bdot_paths = _bdot10k_packages(sheets, cache_dir, mosaic_bbox_2180, bdot10k)
    if not bdot_paths:
        logger.warning("No counties found for the area")
        return tr("0 obiektów, 0 powiatów", "0 features, 0 counties")

    total_features = 0
    failed = []
    for teryt, gpkg in sorted(bdot_paths.items()):
        try:
            lc_stats = import_landcover(
                input_path=gpkg,
                clear_existing=False,
            )
            total_features += lc_stats.get("records_inserted", 0)
            _record(used, BDOT10K, [gpkg])
        except Exception as e:
            logger.warning(f"Land cover of TERYT {teryt}: {e}")
            failed.append(teryt)

    imported = len(bdot_paths) - len(failed)
    detail = tr(
        f"{total_features} obiektów, {imported} powiatów",
        f"{total_features} features, {imported} counties",
    )
    if failed:
        listed = ", ".join(failed)
        detail += tr(f", nie wczytano: {listed}", f", not imported: {listed}")
    return detail


def step_soil_hsg(
    sheets: list[str],
    output_dir: Path,
    cache_dir: Path,
    mosaic_bbox_2180: tuple[float, float, float, float] | None = None,
    hsg_raster: Path | None = None,
    bdot10k: dict[str, Path] | None = None,
    hsg_depth_rule: str = DEFAULT_HSG_DEPTH_RULE,
    used: dict[str, set[Path]] | None = None,
    default_hsg: str | None = None,
) -> str:
    """Step 5: Download HSG data from SoilGrids and import to DB.

    The HSG raster of Poland is a version of the private Kartograf store of the
    pipeline (``cache_dir/kartograf``, ADR-061): Kartograf fetches the SoilGrids clay,
    sand and silt of the layers of ``hsg_depth_rule`` (``soil.hsg_depth_rule``,
    ADR-079: by default the five layers of 0-100 cm, of which the least permeable
    gives the group) once, computes the raster from them, and a second run uses it
    again without a request. ``hsg_raster`` is the raster of a set (ADR-067), which
    ``set_inputs`` chose by the same rule, used without a request. Processing: clip to
    project bbox -> warp to EPSG:2180 -> polygonize, a cell without data with the group
    of the nearest one and marked ``assumed`` -> the soil under the wetlands
    (OT_OIMK_A) of the BDOT10k packages of the area (``_bdot10k_packages``, the
    packages of step 4) becomes group D (ADR-078) -> import. An area without any soil
    data takes ``default_hsg`` (``soil.default_hsg``, also ``assumed``); without that
    setting it gets no soil group, so no CN (ADR-097). ``used`` gathers the
    raster and the packages of the wetlands once the soil groups are imported.
    """
    from kartograf import BBox, KartografError, calculate_hsg
    from shapely.geometry import MultiPolygon

    sys.path.insert(0, str(BACKEND_DIR))
    from core.database import get_engine

    if hsg_raster is not None:
        logger.info("HSG: the raster of the set, %s", hsg_raster)
        hsg_path = hsg_raster
    else:
        # --- 1. Poland-wide HSG raster (one-time: a local version is used again) ---
        layers = HSG_DEPTH_RULES[hsg_depth_rule]
        logger.info(
            "HSG: the raster of Poland, %s (a local version is reused)", layers.segment
        )
        # Poland bbox in EPSG:2180 (PL-1992)
        bbox_poland = BBox(
            min_x=167000,
            min_y=29000,
            max_x=860000,
            max_y=814000,
            crs="EPSG:2180",
        )
        try:
            report = calculate_hsg(
                root=private_store_dir(cache_dir),
                bbox=bbox_poland,
                depth=layers.depth,
                depth_rule=layers.depth_rule,
                cache=open_metadata_cache(cache_dir),
            )
        except KartografError as e:
            return f"{tr('pominięto', 'left out')} (SoilGrids: {describe_error(e)})"

        if not report.files:
            reasons = "; ".join(f"{f.unit}: {f.error}" for f in report.failed)
            return f"{tr('pominięto', 'left out')} (SoilGrids: {reasons})"
        hsg_path = report.files[0].file.path

    # --- 2. The soil polygons of the project bbox (utils/soil_groups.py) ---
    bbox_2180 = mosaic_bbox_2180 or sheets_bbox_2180(sheets)
    min_x, min_y, max_x, max_y = bbox_2180
    if min(max_x - min_x, max_y - min_y) < CELL_M:
        return tr(
            "pominięto (bbox zbyt mały dla HSG)", "left out (bbox too small for HSG)"
        )
    soils = soil_polygons(hsg_path, bbox_2180, default_hsg)
    if not soils:
        return tr(
            "brak danych HSG w obszarze: bez CN, dopóki nie podasz soil.default_hsg",
            "no HSG data in the area: no CN until you give soil.default_hsg",
        )

    # --- 3. The soil under the wetlands is group D (ADR-078) ---
    wetland_packages: list[Path] = []
    soils, wetlands_detail = _soils_with_wetlands(
        soils, sheets, cache_dir, mosaic_bbox_2180, bdot10k, wetland_packages
    )
    records = []
    for geom, group, assumed in soils:
        if geom.geom_type == "Polygon":
            geom = MultiPolygon([geom])
        records.append(
            {
                "geom": geom.wkt,
                "hsg_group": group,
                "area_m2": geom.area,
                "assumed": assumed,
            }
        )

    # --- 4. Bbox-scoped DB import ---
    engine = get_engine()
    from sqlalchemy import text

    with engine.connect() as conn:
        conn.execute(
            text(
                "DELETE FROM soil_hsg WHERE ST_Intersects(geom, "
                "ST_MakeEnvelope(:minx, :miny, :maxx, :maxy, 2180))"
            ),
            {"minx": min_x, "miny": min_y, "maxx": max_x, "maxy": max_y},
        )
        left = conn.execute(text("SELECT EXISTS (SELECT 1 FROM soil_hsg)")).scalar()
        record_origins(
            conn,
            "soil_hsg",
            file_origins([hsg_path, *wetland_packages]),
            whole=not left,
        )
        conn.execute(
            text("""
                INSERT INTO soil_hsg (geom, hsg_group, area_m2, assumed)
                VALUES (
                    ST_SetSRID(ST_GeomFromText(:geom), 2180),
                    :hsg_group, :area_m2, :assumed
                )
            """),
            records,
        )
        conn.commit()
    _record(used, SOILGRIDS, [hsg_path])
    _record(used, BDOT10K, wetland_packages)

    # --- 5. Export GeoJSON for the map ---
    try:
        import json

        rows = []
        with engine.connect() as conn2:
            result = conn2.execute(
                text(
                    "SELECT hsg_group, ST_AsGeoJSON(ST_Transform("
                    "ST_SimplifyPreserveTopology(geom, :tolerance), 4326), 6) "
                    "AS geojson, area_m2 FROM soil_hsg"
                ),
                {"tolerance": HSG_MAP_TOLERANCE_M},
            ).fetchall()
            for row in result:
                rows.append(
                    {
                        "type": "Feature",
                        "geometry": json.loads(row.geojson),
                        "properties": {
                            "hsg_group": row.hsg_group,
                            "area_m2": round(row.area_m2, 1),
                        },
                    }
                )

        frontend_data = INSTANCE_DIR / "data"
        frontend_data.mkdir(parents=True, exist_ok=True)
        with open(frontend_data / "soil_hsg.geojson", "w") as f:
            json.dump({"type": "FeatureCollection", "features": rows}, f)
        logger.info(f"HSG GeoJSON exported: {len(rows)} features")
    except Exception as e:
        logger.warning(f"HSG GeoJSON export failed: {e}")

    groups: dict[str, int] = {}
    for r in records:
        g = r["hsg_group"]
        groups[g] = groups.get(g, 0) + 1
    summary = ", ".join(f"{g}: {c}" for g, c in sorted(groups.items()))
    polygons = tr("poligonów", "polygons")
    return f"{len(records)} {polygons} ({summary}), {wetlands_detail}"


def _soils_with_wetlands(
    soils: list[SoilPiece],
    sheets: list[str],
    cache_dir: Path,
    mosaic_bbox_2180: tuple[float, float, float, float] | None,
    bdot10k: dict[str, Path] | None,
    read: list[Path] | None = None,
) -> tuple[list[SoilPiece], str]:
    """Make the soil under the wetlands of the area's packages group D (ADR-078).

    The wetlands are those of the BDOT10k packages of step 4 (``_bdot10k_packages``);
    ``read`` gathers the packages whose wetlands were read. Returns the soil polygons
    and the detail of step 5: the area made group D, or that no package was found, and
    then the soil groups of the raster stay.
    """
    from scripts.import_landcover import (
        WETLAND_HSG,
        read_wetlands,
        soils_with_wetlands,
    )

    try:
        packages = _bdot10k_packages(sheets, cache_dir, mosaic_bbox_2180, bdot10k)
    except Exception as e:
        logger.warning("HSG: no BDOT10k packages for the wetlands: %s", e)
        packages = {}
    if not packages:
        return soils, tr(
            "bez mokradeł (brak paczek BDOT10k)", "no wetlands (no BDOT10k packages)"
        )

    wetlands = []
    for teryt, gpkg in sorted(packages.items()):
        try:
            wetlands.extend(read_wetlands(gpkg))
            if read is not None:
                read.append(gpkg)
        except Exception as e:
            logger.warning("HSG: the wetlands of TERYT %s not read: %s", teryt, e)
    pieces = soils_with_wetlands(soils, wetlands)
    wet_km2 = (
        sum(p.geom.area for p in pieces if p.group == WETLAND_HSG)
        - sum(s.geom.area for s in soils if s.group == WETLAND_HSG)
    ) / 1e6
    logger.info(
        "HSG: %d wetlands of %d packages, %.2f km2 of soil made group %s",
        len(wetlands),
        len(packages),
        wet_km2,
        WETLAND_HSG,
    )
    return pieces, f"{tr('mokradła', 'wetlands')} {wet_km2:.2f} km² → {WETLAND_HSG}"


def _saved_raster(nmt_dir: Path, name: str) -> Path | None:
    """Return the raster ``dem_mosaic_<name>`` of the network of step 3, or None.

    A run by PGW units (ADR-071) leaves its VRT mosaics in the run directory that
    ``active_run.json`` of ``nmt_dir`` points at (``core.active_run``); a run of the
    whole raster saves GeoTIFFs in ``nmt_dir`` and removes that pointer. So the run's
    VRT when the pointer is valid and the run has the raster, else the GeoTIFF.
    """
    mosaic = active_run_raster(nmt_dir, name)
    if mosaic is not None:
        return mosaic
    tif = nmt_dir / f"dem_mosaic_{name}.tif"
    return tif if tif.exists() else None


def step_depressions(output_dir: Path) -> str:
    """Step 6: Generate depressions (blue spots)."""
    sys.path.insert(0, str(BACKEND_DIR))
    from core.database import get_db_session
    from scripts.generate_depressions import (
        compute_depressions,
        generate_overlay,
        insert_depressions,
    )

    nmt_dir = output_dir / "nmt"
    dem_path = _saved_raster(nmt_dir, "01_dem")
    filled_path = _saved_raster(nmt_dir, "02_filled")

    # Fallback: try VRT for DEM
    if dem_path is None:
        dem_path = nmt_dir / "dem_mosaic.vrt"
    if filled_path is None:
        raise FileNotFoundError(
            f"no filled DEM {nmt_dir / 'dem_mosaic_02_filled.tif'}: step 3 saves it"
        )

    # The scan computes the depressions tile by tile while they are inserted.
    scan = compute_depressions(str(dem_path), str(filled_path))
    with get_db_session() as db:
        n_inserted = insert_depressions(db, scan, replace=True)
        # The rasters of step 3 hold what the network was made from
        copy_origins(db, "streams", "depressions")
        db.commit()

    # Generate overlay PNG
    data_dir = INSTANCE_DIR / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    generate_overlay(
        scan.overview,
        str(data_dir / "depressions.png"),
        str(data_dir / "depressions.json"),
    )

    return tr(f"{n_inserted} zagłębień", f"{n_inserted} depressions")


def step_tiles() -> str:
    """Step 7: Generate MVT tiles (requires tippecanoe)."""
    if on_path("tippecanoe") is None:
        logger.warning("tippecanoe not found, no MVT tiles: pip install tippecanoe")
        return tr("brak tippecanoe", "no tippecanoe")

    tiles_dir = INSTANCE_DIR / "tiles"
    tiles_dir.mkdir(parents=True, exist_ok=True)

    run_program(
        [
            sys.executable,
            "-m",
            "scripts.generate_tiles",
            "--output-dir",
            str(tiles_dir),
        ],
        cwd=BACKEND_DIR,
    )

    return "OK"


def step_overlays(output_dir: Path) -> str:
    """Step 8: Generate DEM and streams overlay PNG."""
    sys.path.insert(0, str(BACKEND_DIR))
    from scripts.generate_dem_overlay import generate_overlay as dem_overlay
    from scripts.generate_streams_overlay import generate_overlay as streams_overlay

    nmt_dir = output_dir / "nmt"
    data_dir = INSTANCE_DIR / "data"
    data_dir.mkdir(parents=True, exist_ok=True)

    generated = []

    # DEM overlay (prefer VRT, fallback to TIF or original DEM)
    dem_input = None
    for candidate in [
        nmt_dir / "dem_mosaic.vrt",
        nmt_dir / "dem_mosaic.tif",
        nmt_dir / "dem_mosaic_01_dem.tif",
    ]:
        if candidate.exists():
            dem_input = candidate
            break

    if dem_input is not None:
        dem_overlay(
            input_path=str(dem_input),
            output_png=str(data_dir / "dem.png"),
            output_meta=str(data_dir / "dem.json"),
            source_crs="EPSG:2180",
        )
        generated.append("DEM")

    # DEM tile pyramid (for high-zoom display)
    # Always regenerate — skip guard caused stale tiles after re-bootstrap
    dem_tiles_dir = data_dir / "dem_tiles"
    dem_tiles_meta = data_dir / "dem_tiles.json"
    if dem_input is not None:
        if dem_tiles_dir.exists():
            from scripts.clean import force_rmtree

            force_rmtree(dem_tiles_dir)
            logger.info("Removed old DEM tiles for regeneration")
        logger.info("Generating DEM tile pyramid...")
        from scripts.generate_dem_tiles import generate_tiles as gen_dem_tiles

        gen_dem_tiles(
            input_path=str(dem_input),
            output_dir=str(dem_tiles_dir),
            output_meta=str(dem_tiles_meta),
            source_crs="EPSG:2180",
            min_zoom=8,
            max_zoom=16,
            processes=4,
            # The temporary GeoTIFFs grow with the DEM: on disk, next to it.
            work_dir=str(nmt_dir),
        )
        generated.append("DEM tiles")

    # Streams overlay
    stream_order_path = _saved_raster(nmt_dir, "07_stream_order")
    if stream_order_path is not None:
        streams_overlay(
            input_path=str(stream_order_path),
            output_png=str(data_dir / "streams.png"),
            output_meta=str(data_dir / "streams.json"),
            source_crs="EPSG:2180",
        )
        generated.append("streams")

    return ", ".join(generated) if generated else tr("brak danych", "no data")


def export_bdot_geojson(
    hydro_gpkg: Path,
    output_dir: Path,
    clip_bbox_2180: tuple[float, float, float, float] | None = None,
) -> str:
    """Export BDOT10k hydro layers from GPKG to GeoJSON for the map.

    If clip_bbox_2180 is provided, clips features to the bbox (EPSG:2180)
    before export — keeps only features intersecting the analysis area.
    """
    import fiona
    import geopandas as gpd
    import pandas as pd
    from shapely.geometry import box

    layers = fiona.listlayers(str(hydro_gpkg))
    clip_geom = box(*clip_bbox_2180) if clip_bbox_2180 else None

    # Lakes (polygons) — OT_PTWP_A
    lakes_count = 0
    if "OT_PTWP_A" in layers:
        gdf = gpd.read_file(hydro_gpkg, layer="OT_PTWP_A")
        if not gdf.empty:
            if clip_geom is not None:
                gdf = gdf[gdf.intersects(clip_geom)]
            gdf["source_layer"] = "OT_PTWP_A"
            gdf = gdf.to_crs("EPSG:4326")
            gdf.to_file(output_dir / "bdot_lakes.geojson", driver="GeoJSON")
            lakes_count = len(gdf)

    # Streams (lines) — OT_SWRS_L + OT_SWKN_L + OT_SWRM_L
    stream_layers = ["OT_SWRS_L", "OT_SWKN_L", "OT_SWRM_L"]
    stream_gdfs = []
    for layer_name in stream_layers:
        if layer_name in layers:
            gdf = gpd.read_file(hydro_gpkg, layer=layer_name)
            if not gdf.empty:
                if clip_geom is not None:
                    gdf = gdf[gdf.intersects(clip_geom)]
                gdf["source_layer"] = layer_name
                stream_gdfs.append(gdf)

    streams_count = 0
    if stream_gdfs:
        merged = gpd.GeoDataFrame(pd.concat(stream_gdfs, ignore_index=True))
        merged = merged.to_crs("EPSG:4326")
        merged.to_file(output_dir / "bdot_streams.geojson", driver="GeoJSON")
        streams_count = len(merged)

    return f"{lakes_count} water bodies, {streams_count} streams"


def step_serve(port: int) -> str:
    """Step 9: Start full Docker Compose stack."""
    if port != 8080:
        update_env_file("HYDROGRAF_PORT", str(port))

    run_program(["docker", "compose", "up", "-d"], cwd=PROJECT_ROOT)

    url = f"http://localhost:{port}/health"
    if wait_for_health(url, timeout=30):
        return f"http://localhost:{port}"
    else:
        logger.warning(f"The health check did not answer at {url}")
        return f"http://localhost:{port} ({tr('brak health', 'no health')})"


# ---------------------------------------------------------------------------
# Main pipeline
# ---------------------------------------------------------------------------


def run_pipeline(
    sheets: list[str],
    output_dir: Path,
    cache_dir: Path,
    port: int,
    skips: set[int],
    waterbody_mode: str = "none",
    waterbody_min_area_m2: float | None = None,
    resolution: str = "5m",
    sewer_config: dict[str, Any] | None = None,
    inputs: SetInputs | None = None,
    stream_burning: str = "all",
    units_path: Path | None = None,
    units_area: tuple[Path, str | None] | None = None,
    units_scratch_dir: Path | None = None,
    units_catchments: tuple[Path, str | None, str] | None = None,
    units_resume: bool = True,
    fill_enclosed_nodata: bool = False,
    coverage_area: BaseGeometry | None = None,
    scale: str = "1:10000",
    allow_uncovered: bool = False,
    hsg_depth_rule: str = DEFAULT_HSG_DEPTH_RULE,
    used: dict[str, set[Path]] | None = None,
    default_hsg: str | None = None,
):
    """Run the full 9-step bootstrap pipeline.

    With ``inputs``, the checked files of a set of an Archiwista project (ADR-067),
    steps 2 to 5 read the pinned files and download nothing. With ``units_path``
    step 3 processes the mosaic by PGW units (``step_process_dem``), and with
    ``fill_enclosed_nodata`` it interpolates the nodata the mosaic encloses first.
    With ``coverage_area`` (EPSG:2180) step 3 first refuses sheets that leave part
    of it, or a hole of their mosaic, uncovered (ADR-076; ``allow_uncovered``: a
    warning); a run from a set is checked before step 1. Step 5 downloads the HSG
    raster of ``hsg_depth_rule`` (ADR-079); a set's raster has that rule already; an
    area without soil data takes the group ``default_hsg``, if any (ADR-097).
    ``used`` gathers the provider files steps 3 to 5 used, by product, for the
    sources of ``instance.json``.
    """
    tracker = StepTracker(TOTAL_STEPS, skips)
    downloaded_files: list[Path] = []

    cache_dir.mkdir(parents=True, exist_ok=True)

    # Step 1: Infrastructure (CRITICAL)
    if not tracker.is_skipped(1):
        t0 = tracker.start(1)
        try:
            detail = step_infra()
            tracker.done(1, t0, detail)
        except Exception as e:
            tracker.fail(1, t0, str(e), failure=e)
            return tracker

    # Step 2: Download NMT (CRITICAL)
    if not tracker.is_skipped(2):
        t0 = tracker.start(2)
        try:
            if inputs is not None:
                downloaded_files, detail = step_set_nmt(inputs)
            else:
                downloaded_files, detail = step_download_nmt(
                    sheets, cache_dir, resolution=resolution
                )
            tracker.done(2, t0, detail)
        except Exception as e:
            tracker.fail(2, t0, describe_error(e), failure=e)
            return tracker

    # Variable populated by step 3 and forwarded to steps 4-5
    mosaic_bbox = None

    # Step 3: Process DEM (CRITICAL)
    if not tracker.is_skipped(3):
        t0 = tracker.start(3)
        try:
            if coverage_area is not None:
                # The sheets step 2 gave: a sheet without data is not among them
                check_nmt_coverage(
                    coverage_area,
                    [path.stem for path in downloaded_files],
                    scale=scale,
                    resolution=resolution,
                    allow_uncovered=allow_uncovered,
                )
            _, detail, mosaic_bbox = step_process_dem(
                downloaded_files,
                output_dir,
                cache_dir,
                waterbody_mode=waterbody_mode,
                waterbody_min_area_m2=waterbody_min_area_m2,
                sewer_config=sewer_config,
                bdot10k=inputs.counties if inputs is not None else None,
                stream_burning=stream_burning,
                units_path=units_path,
                units_area=units_area,
                units_scratch_dir=units_scratch_dir,
                units_catchments=units_catchments,
                units_resume=units_resume,
                resolution=resolution,
                fill_enclosed_nodata=fill_enclosed_nodata,
                used=used,
            )
            tracker.done(3, t0, detail)
        except Exception as e:
            tracker.fail(3, t0, str(e), failure=e)
            return tracker

    # Step 4: Land cover (OPTIONAL)
    if not tracker.is_skipped(4):
        t0 = tracker.start(4)
        try:
            detail = step_landcover(
                sheets,
                output_dir,
                cache_dir,
                mosaic_bbox_2180=mosaic_bbox,
                bdot10k=inputs.counties if inputs is not None else None,
                used=used,
            )
            tracker.done(4, t0, detail)
        except Exception as e:
            tracker.fail(4, t0, describe_error(e))

    # Step 5: HSG (OPTIONAL)
    if not tracker.is_skipped(5):
        t0 = tracker.start(5)
        try:
            detail = step_soil_hsg(
                sheets,
                output_dir,
                cache_dir,
                mosaic_bbox_2180=mosaic_bbox,
                hsg_raster=inputs.hsg if inputs is not None else None,
                bdot10k=inputs.counties if inputs is not None else None,
                hsg_depth_rule=hsg_depth_rule,
                used=used,
                default_hsg=default_hsg,
            )
            tracker.done(5, t0, detail)
        except Exception as e:
            tracker.fail(5, t0, str(e))

    # Step 6: Depressions (OPTIONAL)
    if not tracker.is_skipped(6):
        t0 = tracker.start(6)
        try:
            detail = step_depressions(output_dir)
            tracker.done(6, t0, detail)
        except Exception as e:
            tracker.fail(6, t0, str(e))

    # Step 7: MVT tiles (OPTIONAL)
    if not tracker.is_skipped(7):
        t0 = tracker.start(7)
        try:
            detail = step_tiles()
            tracker.done(7, t0, detail)
        except Exception as e:
            tracker.fail(7, t0, str(e))

    # Step 8: Overlay PNG (OPTIONAL)
    if not tracker.is_skipped(8):
        t0 = tracker.start(8)
        try:
            detail = step_overlays(output_dir)
            tracker.done(8, t0, detail)
        except Exception as e:
            tracker.fail(8, t0, str(e))

    # Step 9: Start server (OPTIONAL)
    if not tracker.is_skipped(9):
        t0 = tracker.start(9)
        try:
            detail = step_serve(port)
            tracker.done(9, t0, detail)
        except Exception as e:
            tracker.fail(9, t0, str(e))

    return tracker


def plan(
    sheets: list[str],
    output_dir: Path,
    cache_dir: Path,
    port: int,
    skips: set[int],
    inputs: SetInputs | None = None,
    hsg_depth_rule: str = DEFAULT_HSG_DEPTH_RULE,
) -> str:
    """Return what a run would do (with a set: after every check)."""
    count, store = len(sheets), store_dir(cache_dir)
    found = on_path("tippecanoe") is not None
    layers = f"{hsg_depth_rule}: {HSG_DEPTH_RULES[hsg_depth_rule].segment}"
    steps = [
        ".venv, docker compose up -d db, alembic upgrade head",
        tr(
            f"{count} arkuszy do {store / 'nmt'}",
            f"{count} sheets into {store / 'nmt'}",
        ),
        tr(
            "mozaika VRT, stream_network, stream_catchments (zawsze od zera)",
            "VRT mosaic, stream_network, stream_catchments (always anew)",
        ),
        tr(
            f"BDOT10k per powiat (z {count} arkuszy), magazyn {store}",
            f"BDOT10k by county (of {count} sheets), store {store}",
        ),
        tr(
            f"SoilGrids przez Kartograf ({layers}), pod mokradłami BDOT10k grupa D",
            f"SoilGrids through Kartograf ({layers}), group D under the wetlands",
        ),
        tr("z wypełnionego NMT", "from the filled DEM"),
        f"tippecanoe ({tr('jest', 'found') if found else tr('brak', 'missing')})",
        tr(
            f"NMT i cieki do {INSTANCE_DIR / 'data'}",
            f"the DEM and the streams into {INSTANCE_DIR / 'data'}",
        ),
        f"docker compose up -d, port {port}",
    ]
    lines = [
        "Plan (--check):",
        f"  {tr('Katalog danych', 'Data directory')}: {output_dir}",
        f"  {tr('Katalog cache', 'Cache directory')}: {cache_dir}",
    ]
    if inputs is not None:
        lines += _set_lines(inputs)
        steps[1:5] = _set_steps(inputs)
    for i, text in enumerate(steps, 1):
        skip = SYM_SKIP if i in skips else " "
        lines.append(f"  [{i}/{TOTAL_STEPS}] {skip} {step_name(i)}: {text}")
    return "\n".join(lines)


def _set_lines(inputs: SetInputs) -> list[str]:
    """Return what a set gives the run, for a person."""
    pin_set = inputs.pin_set
    state = (
        tr(
            f"zamknięty {pin_set.closed_at} przez {pin_set.closed_by}",
            f"closed {pin_set.closed_at} by {pin_set.closed_by}",
        )
        if pin_set.closed_at is not None
        else tr(
            "zamknięty (bez daty zamknięcia: zestaw sprzed stanu zestawów)",
            "closed (no date: a set from before the sets had a state)",
        )
    )
    source = (
        tr("z pliku projektu", "from the project file")
        if pin_set.pins_sha256
        else tr("obliczony", "computed")
    )
    area = inputs.project.area
    pins, unused = len(pin_set.pins), len(inputs.unused)
    return [
        f"  {tr('Stan:  ', 'State: ')}      {state}",
        f"  {tr('Obszar:', 'Area:  ')}      {inputs.area} "
        f"(SHA-256 {area.sha256 if area else '-'})",
        f"  pins_sha256: {inputs.digest} ({source})",
        f"  {tr('Magazyn:', 'Store:  ')}     {inputs.root}",
        tr(
            f"  Piny:        {pins}; piny Kartografa sprawdzone (SHA-256), "
            f"nieużywane: {unused}; innych producentów: {inputs.foreign}",
            f"  Pins:        {pins}; Kartograf's checked (SHA-256), unused: {unused}; "
            f"of other producers: {inputs.foreign}",
        ),
        *(
            tr(
                f"  NMT {segment} zamiast {nmt_segment(inputs.resolution)} "
                f"({len(codes)} ark.): {', '.join(codes)}",
                f"  NMT {segment} in place of {nmt_segment(inputs.resolution)} "
                f"({len(codes)} sheets): {', '.join(codes)}",
            )
            for segment, codes in inputs.finer_sheets.items()
        ),
    ]


def _set_steps(inputs: SetInputs) -> list[str]:
    """Return the plan of steps 2 to 5 of a run from a set."""
    counties = ", ".join(inputs.counties) or "-"
    which = (
        tr("powiaty mozaiki (PRG)", "counties of the mosaic (PRG)")
        if inputs.counties_checked
        else tr("paczki zestawu", "packages of the set")
    )
    hsg = inputs.hsg.relative_to(inputs.root).as_posix() if inputs.hsg else "-"
    finer = "".join(
        tr(
            f", w tym {len(codes)} ark. z {segment} (uśrednione do "
            f"{inputs.resolution})",
            f", of them {len(codes)} of {segment} (averaged to {inputs.resolution})",
        )
        for segment, codes in inputs.finer_sheets.items()
    )
    segment, count = nmt_segment(inputs.resolution), len(inputs.sheets)
    area = len(inputs.required_sheets)
    return [
        tr(
            f"z zestawu, {segment}: {count} ark. (obszar projektu: {area} ark.)"
            f"{finer}, bez pobierania",
            f"from the set, {segment}: {count} sheets (area of the project: {area})"
            f"{finer}, no download",
        ),
        tr(
            "mozaika VRT z wersji zestawu, stream_network, stream_catchments (zawsze "
            "od zera)",
            "VRT mosaic of the set's versions, stream_network, stream_catchments "
            "(always anew)",
        ),
        tr(
            f"BDOT10k z zestawu, {which}: {counties}",
            f"BDOT10k of the set, {which}: {counties}",
        ),
        tr(
            f"raster z zestawu {hsg}, pod mokradłami paczek zestawu grupa D",
            f"raster of the set {hsg}, group D under the wetlands of its packages",
        ),
    ]


def _utc_now() -> str:
    return datetime.now(UTC).strftime("%Y-%m-%dT%H:%M:%SZ")


def write_set_record(
    path: Path,
    inputs: SetInputs,
    *,
    started_at: str,
    finished_at: str | None,
    status: str,
    stream_burning: str,
    fill_enclosed_nodata: bool,
    hsg_depth_rule: str | None,
) -> None:
    """Write the record of the set a run took its Kartograf data from (ADR-067).

    ``<output>/bootstrap_set.json``: the identity of the set (project, set,
    ``closed_at``, ``pins_sha256``, the pins per product), the BDOT10k streams the
    run burned (``stream_burning``), whether it filled the nodata the mosaic encloses
    (``fill_enclosed_nodata``), the rule of the soil groups of step 5
    (``hsg_depth_rule``, ADR-079; None when step 5 is skipped), when the run started
    and ended, and ``status`` (``running``, ``ok`` or ``failed``: a step 1 to 3
    failed).
    """
    record = {
        "schema": SET_RECORD_SCHEMA,
        **inputs.identity(),
        "stream_burning": stream_burning,
        "fill_enclosed_nodata": fill_enclosed_nodata,
        "hsg_depth_rule": hsg_depth_rule,
        "started_at": started_at,
        "finished_at": finished_at,
        "status": status,
    }
    partial = path.with_name(f".{path.name}.tmp")
    partial.write_text(
        json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    os.replace(partial, path)


def build_parser() -> Parser:
    """Build CLI argument parser."""
    bbox = '--bbox "20.8,52.1,21.2,52.4"'
    parser = Parser(
        "bootstrap",
        tr(
            "Przygotowuje Hydrograf dla obszaru: dane, baza, kafelki i serwer.",
            "Prepares Hydrograf for an area: the data, the database, the tiles and the "
            "server.",
        ),
        more=tr(
            "Z ustawionym HYDROGRAF_KARTOGRAF_ROOT (magazyn Archiwisty, tylko do "
            "odczytu) działa tylko --project z --set.",
            "With HYDROGRAF_KARTOGRAF_ROOT set (Archiwista's store, read only) only "
            "--project with --set works.",
        ),
        examples=(
            f"{bbox} --check",
            "--sheet N-34-131-C-c-2-1,N-34-131-C-c-2-2",
            '--project ../projects/kaczawa --set "Hydrograf 2020" --check',
            f"{bbox} --no-depressions --no-tiles",
        ),
        check=tr(
            "sprawdź dane i pokaż plan; niczego nie pobieraj ani nie zapisuj",
            "check the inputs and show the plan; download and write nothing",
        ),
    )
    parser.section(
        tr("obszar (jedna z czterech opcji)", "the area (one of the four options)")
    )
    parser.option(
        "--bbox",
        tr(
            "prostokąt WGS84: min_lon,min_lat,max_lon,max_lat",
            "box in WGS84: min_lon,min_lat,max_lon,max_lat",
        ),
        unit="deg",
        metavar="BOX",
    )
    parser.many(
        "--sheet",
        tr("godła arkuszy, np. N-34-131-C-c-2-1", "sheet codes, N-34-131-C-c-2-1"),
        metavar="CODE",
    )
    parser.option(
        "--geometry",
        tr(
            "plik granicy (SHP/ZIP, GPKG, GeoJSON)",
            "boundary file (SHP/ZIP, GPKG, GeoJSON)",
        ),
        kind=Path,
    )
    parser.option(
        "--project",
        tr(
            "katalog projektu Archiwisty: dane tylko z zamkniętego zestawu --set, "
            "sprawdzone SHA-256, bez pobierania (ADR-067)",
            "directory of an Archiwista project: data from the closed set --set "
            "alone, checked by SHA-256, no download (ADR-067)",
        ),
        kind=Path,
        metavar="DIR",
    )
    parser.one_of("--bbox", "--sheet", "--geometry", "--project", required=True)
    parser.option(
        "--set",
        tr(
            "zestaw projektu (wielkość liter bez znaczenia)",
            "set of the project (letter case does not matter)",
        ),
        metavar="NAME",
    )
    parser.needs("--project", "--set")
    parser.needs("--set", "--project")
    parser.option(
        "--layer",
        tr(
            "warstwa pliku granicy (domyślnie pierwsza)",
            "layer of the boundary file (default: the first)",
        ),
    )
    parser.option(
        "--area-name",
        tr(
            "nazwa obszaru na ekranie powitalnym (domyślnie nazwa projektu albo pliku "
            "granicy)",
            "name of the area on the welcome screen (default: that of the project or "
            "of the boundary file)",
        ),
    )
    parser.section(tr("dane", "the data"))
    parser.option(
        "--resolution",
        tr("rozdzielczość NMT; 1m jest wolna", "resolution of the NMT; 1m is slow"),
        choices=("1m", "5m"),
        default="5m",
    )
    add_scale(parser)
    parser.switch(
        "--allow-uncovered",
        tr(
            "ostrzeż zamiast odmawiać, gdy arkusze NMT zostawiają część obszaru bez "
            "danych (ADR-076)",
            "warn instead of refusing when the NMT sheets leave part of the area "
            "without data (ADR-076)",
        ),
    )
    parser.option(
        "--output-dir",
        tr("katalog danych", "directory of the data"),
        short="-o",
        kind=Path,
        default=DEFAULT_DATA_DIR,
    )
    parser.option(
        "--cache-dir",
        tr(
            "katalog pobrań, z magazynem Kartografa w kartograf/ (domyślnie "
            "paths.cache_dir konfiguracji)",
            "directory of the downloads, with the Kartograf store in kartograf/ "
            "(default: paths.cache_dir of the configuration)",
        ),
        kind=Path,
    )
    parser.option(
        "--config-file",
        tr("plik konfiguracji YAML", "the YAML configuration file"),
        default=DEFAULT_CONFIG_FILE,
        metavar="FILE",
    )
    parser.option(
        "--port",
        tr("port HTTP serwera", "HTTP port of the server"),
        kind=int,
        default=8080,
    )
    parser.section(tr("kroki (--no-X pomija krok)", "steps (--no-X leaves one out)"))
    for name, text in (
        ("infra", tr("krok 1: .venv, Docker, migracje", "step 1: .venv, Docker, DB")),
        ("landcover", tr("krok 4: pokrycie terenu", "step 4: land cover")),
        ("hsg", tr("krok 5: grupy glebowe HSG", "step 5: soil groups (HSG)")),
        ("depressions", tr("krok 6: zagłębienia terenu", "step 6: depressions")),
        ("tiles", tr("krok 7: kafelki MVT", "step 7: MVT tiles")),
        ("overlays", tr("krok 8: obrazy PNG", "step 8: PNG images")),
        ("serve", tr("krok 9: start serwera", "step 9: start of the server")),
    ):
        parser.switch(f"--{name}", text, default=True)
    add_waterbodies(parser)
    parser.section(tr("kanalizacja deszczowa", "storm sewer"))
    parser.switch(
        "--sewer-enabled",
        tr(
            "uwzględnij kanalizację (domyślnie sewer.enabled konfiguracji)",
            "take the sewer into account (default: sewer.enabled of the configuration)",
        ),
        default=None,
    )
    parser.option(
        "--sewer-file",
        tr(
            "plik sieci (GPKG, SHP, GeoJSON)",
            "file of the network (GPKG, SHP, GeoJSON)",
        ),
    )
    parser.option(
        "--sewer-layer",
        tr("warstwa linii tego pliku", "layer of the lines of that file"),
    )
    add_units_options(
        parser,
        tr(
            "GeoPackage PGW Kartografa: krok 3 liczy jednostkami, z tym samym wynikiem",
            "Kartograf's PGW GeoPackage: step 3 works by units, with the same results",
        ),
    )
    return parser


def _configuration(path: str) -> dict[str, Any]:
    """Return the pipeline's YAML configuration, its values checked."""
    from core.config import load_config
    from core.hydrology import STREAM_BURNING_MODES

    if path != DEFAULT_CONFIG_FILE:
        require_path("--config-file", Path(path))
    config = load_config(path)
    logger.info(f"Configuration: {path}")
    dem, soil = config["dem"], config["soil"]
    for name, value, allowed in (
        ("dem.stream_burning", dem["stream_burning"], STREAM_BURNING_MODES),
        ("soil.hsg_depth_rule", soil["hsg_depth_rule"], tuple(HSG_DEPTH_RULES)),
        ("soil.default_hsg", soil["default_hsg"], (None, *HSG_GROUPS)),
    ):
        if value not in allowed:
            listed = ", ".join("null" if v is None else v for v in allowed)
            raise refused(
                f"{name} in {path} must be one of {listed}, not {value!r}",
                "--config-file",
            )
    if not isinstance(dem["fill_enclosed_nodata"], bool):
        raise refused(
            f"dem.fill_enclosed_nodata in {path} must be true or false, "
            f"not {dem['fill_enclosed_nodata']!r}",
            "--config-file",
        )
    logger.info("Stream burning: %s", dem["stream_burning"])
    logger.info("Enclosed nodata filled: %s", dem["fill_enclosed_nodata"])
    logger.info(
        "Soil groups (HSG): %s, without soil data: %s",
        soil["hsg_depth_rule"],
        soil["default_hsg"],
    )
    return config


def _left_out(args: argparse.Namespace) -> set[int]:
    """Return the numbers of the steps a run leaves out."""
    return {
        number
        for number, (name, _, _) in enumerate(STEPS, 1)
        if getattr(args, name, True) is False
    }


def _area(
    args: argparse.Namespace,
) -> tuple[list[str], tuple[float, float, float, float], BaseGeometry]:
    """Return the sheets and the box of the area, and what the mosaic must cover."""
    from kartograf import ParseError as KartografParseError
    from kartograf import ValidationError as KartografValidationError

    from core.boundary import load_boundary

    if args.geometry:
        require_path("--geometry", args.geometry)
    try:
        if args.geometry:
            sheets, bbox = resolve_boundary_file(args.geometry, args.scale, args.layer)
        else:
            sheets, bbox = resolve_sheets(
                parse_bbox(args.bbox) if args.bbox else None,
                args.sheet or None,
                args.scale,
            )
    except (ValueError, KartografValidationError, KartografParseError) as error:
        name = "--geometry" if args.geometry else "--sheet" if args.sheet else "--bbox"
        raise refused(error, name) from error
    if not sheets:
        raise NoDataError("no_sheets", reason="no_sheets")
    if args.geometry:
        return sheets, bbox, area_2180(load_boundary(args.geometry, args.layer))
    if args.sheet:
        return sheets, bbox, unary_union([sheet_frame(sheet) for sheet in sheets])
    return sheets, bbox, area_2180(box(*bbox))


def _set_inputs(
    args: argparse.Namespace, cache_dir: Path, skips: set[int], hsg_depth_rule: str
) -> SetInputs:
    """Return the checked inputs of a set: every check of ADR-067, before step 1."""
    from core.boundary import load_boundary

    inputs = set_inputs(
        args.project,
        args.set,
        resolution=args.resolution,
        cache_dir=cache_dir,
        landcover=4 not in skips,
        hsg=5 not in skips,
        hsg_depth_rule=hsg_depth_rule,
    )
    # ADR-076: the sheets of the set cover the area and enclose no hole
    check_nmt_coverage(
        area_2180(load_boundary(inputs.area)),
        inputs.sheets,
        scale=SHEET_SCALE,
        resolution=args.resolution,
        allow_uncovered=args.allow_uncovered,
    )
    logger.info(
        "Bootstrap from a set: %s",
        json.dumps(inputs.identity(), ensure_ascii=False),
    )
    return inputs


def _run(args: argparse.Namespace) -> Result:
    if args.units_file is not None:
        # The layers step 3 reads, refused now and in the plan, not after the mosaic
        from core.unit_ownership import check_pgw_file

        try:
            check_pgw_file(args.units_file)
        except ValueError as error:
            raise refused(error, "--units-file") from error
    if args.project is None:
        # --bbox, --sheet and --geometry download: never into a shared store
        refuse_shared_store()

    config = _configuration(args.config_file)
    stream_burning = config["dem"]["stream_burning"]
    fill_enclosed_nodata = config["dem"]["fill_enclosed_nodata"]
    hsg_depth_rule = config["soil"]["hsg_depth_rule"]

    output_dir = args.output_dir
    cache_dir = args.cache_dir or Path(
        config.get("paths", {}).get("cache_dir", str(DEFAULT_CACHE_DIR))
    )
    if not cache_dir.is_absolute():
        cache_dir = PROJECT_ROOT / cache_dir
    cache_dir = cache_dir.resolve()
    skips = _left_out(args)

    inputs: SetInputs | None = None
    # The area the NMT mosaic must cover, checked after step 2 (ADR-076)
    coverage_area: BaseGeometry | None = None
    if args.project is not None:
        with tempfile.TemporaryDirectory(prefix="hydrograf-check-") as nowhere:
            # The answers of the county register go into the cache; a plan makes none
            kept = cache_dir.is_dir() or not args.check
            answers = cache_dir if kept else Path(nowhere)
            inputs = _set_inputs(args, answers, skips, hsg_depth_rule)
        sheets, bbox = list(inputs.sheets), inputs.area_bbox_wgs84
    else:
        sheets, bbox, coverage_area = _area(args)

    about = header(bbox, sheets, args.port, boundary_file=args.geometry, inputs=inputs)
    document: dict[str, Any] = {
        "bbox": list(bbox),
        "sheets": sheets,
        "output_dir": str(output_dir),
        "cache_dir": str(cache_dir),
        "set": inputs.identity() if inputs is not None else None,
    }
    if args.check:
        document["steps"] = [
            {"step": name, "status": "skip" if number in skips else "planned"}
            for number, (name, _, _) in enumerate(STEPS, 1)
        ]
        steps = plan(
            sheets,
            output_dir,
            cache_dir,
            args.port,
            skips,
            inputs=inputs,
            hsg_depth_rule=hsg_depth_rule,
        )
        return Result(document, f"{about}{steps}")
    print(about)
    output_dir.mkdir(parents=True, exist_ok=True)
    cache_dir.mkdir(parents=True, exist_ok=True)

    # Build sewer config: CLI flags override config.yaml
    sewer_config = config.get("sewer", {})
    if args.sewer_enabled is not None:
        sewer_config["enabled"] = args.sewer_enabled
    if args.sewer_file:
        sewer_config.setdefault("source", {})["path"] = args.sewer_file
        sewer_config["source"]["type"] = "file"
    if args.sewer_layer:
        sewer_config.setdefault("source", {})["lines_layer"] = args.sewer_layer

    # Wrap in top-level dict (process_dem expects sewer_config["sewer"])
    full_sewer_config = {"sewer": sewer_config} if sewer_config.get("enabled") else None

    # The record of the set ties the data of this run to it; a run without a set
    # leaves none (ADR-067). The soil groups have a rule only when step 5 runs.
    record = output_dir / SET_RECORD_NAME
    started_at = _utc_now()
    soil_rule = None if 5 in skips else hsg_depth_rule
    if inputs is not None:
        write_set_record(
            record,
            inputs,
            started_at=started_at,
            finished_at=None,
            status="running",
            stream_burning=stream_burning,
            fill_enclosed_nodata=fill_enclosed_nodata,
            hsg_depth_rule=soil_rule,
        )
    else:
        record.unlink(missing_ok=True)

    # The PGW units are the units of the analysis area, where the run has one
    units_area: tuple[Path, str | None] | None = None
    if args.units_file is not None:
        if inputs is not None:
            units_area = (inputs.area, None)
        elif args.geometry:
            units_area = (args.geometry, args.layer)
    units_catchments: tuple[Path, str | None, str] | None = None
    if args.units_catchments_file is not None:
        units_catchments = (
            args.units_catchments_file,
            args.units_catchments_layer,
            args.units_catchments_key,
        )

    # Run pipeline
    total_start = time.time()
    used: dict[str, set[Path]] = {}
    tracker = run_pipeline(
        sheets,
        output_dir,
        cache_dir,
        args.port,
        skips,
        waterbody_mode=args.waterbody_mode,
        waterbody_min_area_m2=args.waterbody_min_area_m2,
        resolution=args.resolution,
        sewer_config=full_sewer_config,
        inputs=inputs,
        stream_burning=stream_burning,
        units_path=args.units_file,
        units_area=units_area,
        units_scratch_dir=args.units_scratch_dir,
        units_catchments=units_catchments,
        units_resume=args.resume,
        fill_enclosed_nodata=fill_enclosed_nodata,
        coverage_area=coverage_area,
        scale=args.scale,
        allow_uncovered=args.allow_uncovered,
        hsg_depth_rule=hsg_depth_rule,
        used=used,
        default_hsg=config["soil"]["default_hsg"],
    )
    elapsed = time.time() - total_start

    if inputs is not None:
        write_set_record(
            record,
            inputs,
            started_at=started_at,
            finished_at=_utc_now(),
            status="ok" if tracker.failure is None else "failed",
            stream_burning=stream_burning,
            fill_enclosed_nodata=fill_enclosed_nodata,
            hsg_depth_rule=soil_rule,
        )
    if tracker.failure is not None:
        raise tracker.failure
    write_instance(args, inputs, soil_rule, used)

    document["steps"] = [
        {
            "step": name,
            "status": tracker.statuses[index],
            "elapsed_s": round(tracker.timings[index], 1),
        }
        for index, (name, _, _) in enumerate(STEPS)
    ]
    total = tr(f"Czas całkowity: {elapsed:.1f} s", f"Total time: {elapsed:.1f} s")
    return Result(
        document,
        "\n".join([*tracker.lines(), total]),
        [Remark("step_failed", error, error) for error in tracker.errors],
    )


def main(argv: Sequence[str] | None = None) -> None:
    """Run the bootstrap pipeline."""
    run(build_parser, _run, argv)


def write_instance(
    args: argparse.Namespace,
    inputs: SetInputs | None,
    hsg_depth_rule: str | None,
    used: dict[str, set[Path]] | None = None,
) -> None:
    """Write ``instance/data/instance.json`` after a run whose steps 1 to 3 passed.

    The area is the set's project area, else ``--geometry``; a run by ``--bbox`` or
    ``--sheet`` has no boundary, so no area in km². ``hsg_depth_rule`` is the rule
    of the soil groups of step 5 (None: the step was skipped). The sources are the
    products of the files the run used (``used``), dated from their Kartograf
    metadata, over those of the file written before (a skipped step keeps its
    product's entry). The file only describes the instance to users and dates the
    line G of the API: a failure to write it is a warning, not a failed run.
    """
    boundary = inputs.area if inputs is not None else args.geometry
    frontend_data = INSTANCE_DIR / "data"
    try:
        info = build_instance_info(
            generated_at=_utc_now(),
            area_name=args.area_name,
            boundary=boundary,
            boundary_layer=None if inputs is not None else args.layer,
            set_identity=inputs.identity() if inputs is not None else None,
            nmt_resolution_m=resolution_m(args.resolution),
            nmt_vertical_crs=NMT_VERTICAL_CRS,
            hsg_depth_rule=hsg_depth_rule,
            sources=merged_sources(
                read_sources(frontend_data), data_sources(used or {})
            ),
        )
        path = write_instance_info(frontend_data, info)
    except (OSError, ValueError) as e:
        logger.warning(f"instance.json not written: {e}")
        return
    logger.info(f"Description of the instance: {path}")


if __name__ == "__main__":
    main()
