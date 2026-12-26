r"""
Pipeline script to download and process spatial data for a specified area.

This script combines:
1. Downloading NMT data from GUGiK using Kartograf (multiple tiles)
2. Creating VRT mosaic from downloaded tiles (ensures hydrological continuity)
3. (Optional) Downloading BDOT10k hydrographic data for stream burning
4. Processing mosaic with pyflwdir (fill depressions, flow direction, accumulation)
5. Loading data into PostgreSQL/PostGIS (stream_network, stream_catchments)
6. (Optional) Downloading land cover data from BDOT10k
7. (Optional) Loading land cover into land_cover table

IMPORTANT: Multiple tiles are merged into a VRT (Virtual Raster) before
hydrological analysis. This ensures correct flow routing across tile
boundaries - water can flow from one tile to another without artifacts.

The downloads (NMT sheets and BDOT10k packages) go into the Kartograf store
``<output>/kartograf`` (ADR-061); the mosaic and the intermediates are files of
``<output>``.

Requires:
- Kartograf for data download
- GDAL for VRT creation (gdalbuildvrt)

Usage
-----
    cd backend
    python -m scripts.prepare_area --help
    python -m scripts.prepare_area --latitude 52.23 --longitude 21.01 --check

Examples
--------
    # Full pipeline for area (NMT only)
    python -m scripts.prepare_area \
        --latitude 52.23 --longitude 21.01 \
        --buffer-km 5

    # With BDOT10k stream burning
    python -m scripts.prepare_area \
        --latitude 52.23 --longitude 21.01 \
        --buffer-km 5 \
        --hydro

    # With land cover data (BDOT10k)
    python -m scripts.prepare_area \
        --latitude 52.23 --longitude 21.01 \
        --buffer-km 5 \
        --landcover

    # Keep downloaded files and save intermediates
    python -m scripts.prepare_area \
        --latitude 52.23 --longitude 21.01 \
        --keep-downloads \
        --save-intermediates
"""

import argparse
import logging
import shutil
import tempfile
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from core.errors import InternalError, NoDataError
from core.height_systems import heights_crs, sheets_vertical_crs
from scripts._cli import Parser, Remark, Result, run, tr
from scripts._options import add_point, add_scale, add_waterbodies

logger = logging.getLogger(__name__)


def prepare_area(
    lat: float,
    lon: float,
    buffer_km: float = 5.0,
    scale: str = "1:10000",
    batch_size: int = 10000,
    keep_downloads: bool = True,
    save_intermediates: bool = False,
    output_dir: Path | None = None,
    with_landcover: bool = False,
    with_hydro: bool = False,
    burn_depth_m: float = 2.0,
    waterbody_mode: str = "none",
    waterbody_min_area_m2: float | None = None,
) -> dict[str, Any]:
    """
    Download and process NMT data for an area around a point.

    Parameters
    ----------
    lat : float
        Latitude (WGS84)
    lon : float
        Longitude (WGS84)
    buffer_km : float
        Buffer radius in kilometers
    scale : str
        Map scale for sheet selection
    batch_size : int
        Batch size of the land cover insert (``with_landcover``)
    keep_downloads : bool
        If True, keep downloaded .asc files
    save_intermediates : bool
        If True, save intermediate GeoTIFF files
    output_dir : Path, optional
        Output directory: the Kartograf store of the downloads is
        ``<output_dir>/kartograf``; the mosaic and the intermediates are written here
        (default: temp directory)
    with_landcover : bool
        If True, also download and import land cover data (BDOT10k)
    with_hydro : bool
        If True, download BDOT10k hydrographic data and burn streams into DEM
    burn_depth_m : float
        Burn depth in meters for stream burning (default: 2.0)
    waterbody_mode : str
        Waterbody handling mode: "auto", "none", or path to custom file
    waterbody_min_area_m2 : float, optional
        Minimum waterbody area in m²

    Returns
    -------
    dict
        Processing statistics including:
        - sheets_found: number of sheets identified
        - sheets_downloaded: number of sheets successfully downloaded
        - sheets_processed: number of sheets processed
        - total_cells: total cells imported
        - stream_cells: number of stream cells
        - burn_cells: number of burned cells (if with_hydro)
        - landcover_features: number of land cover features (if with_landcover)
    """
    from scripts.download_dem import download_for_point
    from scripts.process_dem import process_dem
    from utils.kartograf_store import (
        describe_error,
        download_bdot10k,
        metadata_cache_path,
        store_dir,
    )
    from utils.sheet_lookup import sheets_for_point_buffer

    stats: dict[str, Any] = {
        "sheets_found": 0,
        "sheets_downloaded": 0,
        "sheets_processed": 0,
        "total_cells": 0,
        "stream_cells": 0,
        "errors": [],
    }

    # Step 1: Find sheets for the area
    logger.info("=" * 60)
    logger.info("Step 1: Finding sheets for area")
    logger.info("=" * 60)

    sheets = sheets_for_point_buffer(lat, lon, buffer_km, scale)
    stats["sheets_found"] = len(sheets)

    logger.info(f"Point: ({lat}, {lon})")
    logger.info(f"Buffer: {buffer_km} km")
    logger.info(f"Scale: {scale}")
    logger.info(f"Sheets found: {len(sheets)}")

    for sheet in sheets:
        logger.info(f"  {sheet}")

    if not sheets:
        logger.warning("No sheets found for the specified area!")
        return stats

    # Step 2: Download sheets
    logger.info("=" * 60)
    logger.info("Step 2: Downloading NMT data from GUGiK")
    logger.info("=" * 60)

    # Use temp directory or specified output
    if output_dir is None:
        if keep_downloads:
            output_dir = Path(__file__).parent.parent.parent / "data" / "nmt"
        else:
            output_dir = Path(tempfile.mkdtemp(prefix="hydrolog_nmt_"))
            logger.info(f"Using temp directory: {output_dir}")
    else:
        output_dir = Path(output_dir)

    output_dir.mkdir(parents=True, exist_ok=True)

    report = download_for_point(
        lat=lat,
        lon=lon,
        buffer_km=buffer_km,
        root=store_dir(output_dir),
        metadata_cache_path=metadata_cache_path(output_dir),
        scale=scale,
    )
    downloaded_files = report.paths

    stats["sheets_downloaded"] = len(downloaded_files)
    stats["sheets_no_coverage"] = report.no_coverage
    logger.info(f"Downloaded {len(downloaded_files)} files")

    # Step 3: Create mosaic from all tiles (VRT or GeoTIFF)
    logger.info("=" * 60)
    logger.info("Step 3: Creating DEM mosaic")
    logger.info("=" * 60)

    from utils.raster_utils import create_vrt_mosaic, get_mosaic_info, in_precedence

    # Try VRT first, fallback to GeoTIFF if GDAL unavailable
    mosaic_path = output_dir / "dem_mosaic.vrt"

    vertical = sheets_vertical_crs(downloaded_files)
    try:
        mosaic_path = create_vrt_mosaic(
            input_files=in_precedence(downloaded_files),
            output_vrt=mosaic_path,
            resolution="highest",
            nodata=-9999.0,
            target_crs=heights_crs(vertical) if vertical else None,
        )

        # Log mosaic info
        mosaic_info = get_mosaic_info(mosaic_path)
        logger.info(
            f"Mosaic dimensions: {mosaic_info['width']} x {mosaic_info['height']}"
        )
        logger.info(f"Total cells: {mosaic_info['total_cells']:,}")
        logger.info(f"Cell size: {mosaic_info['cell_size_m']} m")
        logger.info(f"Estimated memory: {mosaic_info['estimated_memory_mb']:.1f} MB")

        stats["mosaic_path"] = str(mosaic_path)
        stats["mosaic_cells"] = mosaic_info["total_cells"]

    except Exception as e:
        logger.error(f"Mosaic creation failed: {e}")
        stats["errors"].append(f"Mosaic creation: {e}")
        return stats

    # Step 3.5: Download BDOT10k hydrographic data for stream burning (optional)
    burn_streams_path = None
    burned_from: list[Path] = []
    if with_hydro:
        logger.info("=" * 60)
        logger.info("Step 3.5: Downloading BDOT10k hydrographic data")
        logger.info("=" * 60)

        try:
            from kartograf import BBox

            from scripts.download_landcover import merge_hydro_gpkgs
            from utils.nmt_coverage import sheets_bbox_2180

            # The EPSG:2180 box of the sheets; Kartograf finds the counties
            bdot_paths = download_bdot10k(
                output_dir, bbox=BBox(*sheets_bbox_2180(sheets), crs="EPSG:2180")
            )

            if bdot_paths:
                hydro_dir = output_dir.parent / "hydro"
                hydro_dir.mkdir(parents=True, exist_ok=True)
                burn_streams_path = merge_hydro_gpkgs(
                    list(bdot_paths.values()), hydro_dir / "hydro_merged.gpkg"
                )
                burned_from = list(bdot_paths.values())
                logger.info(f"Hydro data downloaded: {sorted(bdot_paths)}")

            stats["hydro_downloaded"] = burn_streams_path is not None
            if burn_streams_path:
                logger.info(f"Stream burning source: {burn_streams_path}")
            else:
                logger.warning("No hydro data downloaded, skipping stream burning")

        except Exception as e:
            logger.warning(f"Hydro download failed: {describe_error(e)}")
            stats["errors"].append(f"Hydro download: {describe_error(e)}")

    # Step 4: Process the mosaic as single continuous DEM
    logger.info("=" * 60)
    logger.info("Step 4: Processing DEM mosaic (hydrological analysis)")
    logger.info("=" * 60)

    try:
        dem_stats = process_dem(
            input_path=mosaic_path,
            dry_run=False,
            save_intermediates=save_intermediates,
            output_dir=output_dir if save_intermediates else None,
            clear_existing=True,  # Clear before processing
            burn_streams_path=burn_streams_path,
            burn_depth_m=burn_depth_m,
            waterbody_mode=waterbody_mode,
            waterbody_min_area_m2=waterbody_min_area_m2,
            made_from=downloaded_files,
            burned_from=burned_from,
        )

        stats["sheets_processed"] = len(downloaded_files)
        stats["total_cells"] = dem_stats.get("valid_cells", 0)
        stats["stream_cells"] = dem_stats.get("stream_cells", 0)
        if "burn_cells" in dem_stats:
            stats["burn_cells"] = dem_stats["burn_cells"]

        logger.info(f"Processed: {dem_stats.get('valid_cells', 0):,} cells")
        logger.info(f"Stream cells: {dem_stats.get('stream_cells', 0):,}")
        logger.info(f"Max accumulation: {dem_stats.get('max_accumulation', 0):,}")
        if "burn_cells" in dem_stats:
            logger.info(f"Burned cells: {dem_stats['burn_cells']:,}")

    except Exception as e:
        logger.error(f"DEM processing failed: {e}")
        stats["errors"].append(f"DEM processing: {e}")
        import traceback

        logger.error(traceback.format_exc())

    # Step 5: Download and import land cover (optional)
    if with_landcover:
        logger.info("=" * 60)
        logger.info("Step 5: Downloading land cover data")
        logger.info("=" * 60)

        try:
            from scripts.import_landcover import import_landcover
            from utils.sheet_lookup import point_buffer_bbox

            # The counties of the area (EPSG:2180 bbox of lat/lon + buffer) come from
            # Kartograf with their packages
            bdot_paths = download_bdot10k(
                output_dir, bbox=point_buffer_bbox(lat, lon, buffer_km)
            )

            total_features = 0
            for _, gpkg_file in sorted(bdot_paths.items()):
                logger.info(f"Downloaded: {gpkg_file}")

                lc_stats = import_landcover(
                    input_path=gpkg_file,
                    batch_size=batch_size,
                    dry_run=False,
                    clear_existing=False,
                )
                total_features += lc_stats.get("records_inserted", 0)

            stats["landcover_features"] = total_features
            logger.info(
                f"Imported {total_features} land cover features "
                f"from {len(bdot_paths)} county package(s)"
            )

            if not bdot_paths:
                logger.warning("No counties found for the land cover area")
                stats["errors"].append("No counties found for the land cover area")

        except ImportError as e:
            logger.warning(f"Land cover support not available: {e}")
            stats["errors"].append(f"Land cover import error: {e}")
        except Exception as e:
            logger.error(f"Land cover processing failed: {describe_error(e)}")
            stats["errors"].append(f"Land cover error: {describe_error(e)}")

    # Cleanup temp directory if not keeping downloads
    if not keep_downloads and output_dir.name.startswith("hydrolog_nmt_"):
        logger.info(f"Cleaning up temp directory: {output_dir}")
        shutil.rmtree(output_dir, ignore_errors=True)

    return stats


def build_parser() -> Parser:
    """Return the parser of the script's command line."""
    point = "--latitude 52.23 --longitude 21.01 --buffer-km 5"
    parser = Parser(
        "prepare_area",
        tr(
            "Pobiera i przetwarza NMT obszaru wokół punktu.",
            "Downloads and processes the NMT of the area around a point.",
        ),
        examples=(f"{point} --check", f"{point} --hydro --landcover"),
        check=tr(
            "pokaż arkusze i kroki; niczego nie pobieraj ani nie zapisuj",
            "show the sheets and the steps; download and write nothing",
        ),
    )
    parser.section(tr("obszar", "the area"))
    add_point(parser, required=True)
    add_scale(parser)
    parser.section(tr("dane BDOT10k", "BDOT10k data"))
    parser.switch(
        "--hydro",
        tr(
            "pobierz cieki BDOT10k i wypal je w NMT",
            "download the BDOT10k streams and burn them into the DEM",
        ),
    )
    parser.option(
        "--burn-depth-m",
        tr("głębokość wypalania cieków", "depth of the burned streams"),
        kind=float,
        default=2.0,
        unit="m",
    )
    parser.switch(
        "--landcover",
        tr(
            "pobierz też pokrycie terenu i wczytaj je do bazy",
            "download the land cover too and import it into the database",
        ),
    )
    parser.option(
        "--batch-size",
        tr(
            "liczba wierszy pokrycia terenu w jednym zapisie",
            "rows of the land cover per insert",
        ),
        kind=int,
        default=10000,
    )
    add_waterbodies(parser)
    parser.section(tr("pliki", "the files"))
    parser.option(
        "--output-dir",
        tr(
            "katalog przebiegu, z magazynem Kartografa w kartograf/ (domyślnie "
            "../data/nmt)",
            "directory of the run, with the Kartograf store in kartograf/ (default: "
            "../data/nmt)",
        ),
        short="-o",
        kind=Path,
    )
    parser.switch(
        "--keep-downloads",
        tr("zachowaj pobrane pliki", "keep the downloaded files"),
        default=True,
    )
    parser.switch(
        "--save-intermediates",
        tr("zapisz rastry pośrednie (GeoTIFF)", "save the intermediate rasters"),
    )
    return parser


def _run(args: argparse.Namespace) -> Result:
    if args.check:
        from utils.sheet_lookup import sheets_for_point_buffer

        sheets = sheets_for_point_buffer(
            args.latitude, args.longitude, args.buffer_km, args.scale
        )
        listed = ", ".join(sheets)
        return Result(
            {"sheets": sheets, "hydro": args.hydro, "landcover": args.landcover},
            tr(
                f"Plan (--check): arkusze NMT ({len(sheets)}): {listed}",
                f"Plan (--check): NMT sheets ({len(sheets)}): {listed}",
            ),
        )

    start_time = time.time()
    stats = prepare_area(
        lat=args.latitude,
        lon=args.longitude,
        buffer_km=args.buffer_km,
        scale=args.scale,
        batch_size=args.batch_size,
        keep_downloads=args.keep_downloads,
        save_intermediates=args.save_intermediates,
        output_dir=args.output_dir,
        with_landcover=args.landcover,
        with_hydro=args.hydro,
        burn_depth_m=args.burn_depth_m,
        waterbody_mode=args.waterbody_mode,
        waterbody_min_area_m2=args.waterbody_min_area_m2,
    )
    logger.info(f"Time elapsed: {time.time() - start_time:.1f}s")
    if stats["sheets_found"] == 0:
        raise NoDataError("no_sheets", reason="no_sheets")
    if stats["sheets_processed"] == 0:
        raise InternalError(
            "nothing_processed",
            reason="nothing_processed",
            cause="; ".join(stats["errors"]) or "-",
        )
    return Result(
        stats,
        tr(
            f"Przetworzone arkusze NMT: {stats['sheets_processed']}, komórki cieków: "
            f"{stats['stream_cells']}",
            f"NMT sheets processed: {stats['sheets_processed']}, stream cells: "
            f"{stats['stream_cells']}",
        ),
        [Remark("step_failed", error, error) for error in stats["errors"]],
    )


def main(argv: Sequence[str] | None = None) -> None:
    """Run the prepare_area script."""
    run(build_parser, _run, argv)


if __name__ == "__main__":
    main()
