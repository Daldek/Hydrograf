r"""
Script to download land cover data from GUGiK (BDOT10k) or Copernicus (CORINE).

Downloads land cover data for a specified area into the Kartograf store of the pipeline
(ADR-061) with ``kartograf.download_landcover``. Supports downloading by:
- Point + buffer (every county the area intersects)
- Sheet code (godlo)
- TERYT code (4-digit county code)

Available data sources:
- BDOT10k: Polish topographic database (all layers downloaded, hydro filtered on merge)
- CORINE: European land cover classification (44 classes), a raster

A file is a version of the store: the GeoPackage of a county is
``<root>/landcover/pl_bdot10k_gpkg/teryt/<teryt>.gpkg``. A version that is already local
is used again without a request (``--force`` fetches it again).

Usage
-----
    cd backend
    python -m scripts.download_landcover --help
    python -m scripts.download_landcover --teryt 1465 --check

Examples
--------
    # Download BDOT10k land cover for area around point
    python -m scripts.download_landcover \
        --latitude 52.23 --longitude 21.01 \
        --buffer-km 5 \
        --root ../cache/kartograf/

    # Download BDOT10k for specific TERYT code (powiat)
    python -m scripts.download_landcover \
        --teryt 1465 \
        --root ../cache/kartograf/

    # Download CORINE land cover
    python -m scripts.download_landcover \
        --latitude 52.23 --longitude 21.01 \
        --provider corine \
        --year 2018
"""

import argparse
import inspect
import logging
import time
from collections.abc import Sequence
from pathlib import Path
from typing import TYPE_CHECKING, Any

from scripts._cli import Parser, Result, missing_option, run, tr
from scripts._options import add_metadata_cache, add_point
from utils.kartograf_store import refuse_shared_store, store_dir

if TYPE_CHECKING:
    from kartograf import LandCoverReport

logger = logging.getLogger(__name__)

HYDRO_LAYER_PREFIXES = ("SWRS", "SWKN", "SWRM", "PTWP")


def merge_hydro_gpkgs(gpkg_paths: list[Path], output_path: Path) -> Path | None:
    """
    Merge multiple per-TERYT hydro GeoPackages into one multi-layer GeoPackage.

    Preserves layer structure (SWRS, SWKN, SWRM, PTWP) as required by
    ``burn_streams_into_dem()`` in ``core/hydrology.py``.

    Parameters
    ----------
    gpkg_paths : list[Path]
        Paths to per-TERYT hydro GeoPackage files
    output_path : Path
        Path for the merged output GeoPackage

    Returns
    -------
    Path or None
        Path to merged file, or None if no data available
    """
    if not gpkg_paths:
        return None

    if len(gpkg_paths) == 1:
        return gpkg_paths[0]

    try:
        import fiona
        import geopandas as gpd
        import pandas as pd
    except ImportError as e:
        logger.error(f"Missing dependency for merge: {e}")
        return None

    # Collect GeoDataFrames per layer name across all files
    layers_data: dict[str, list[gpd.GeoDataFrame]] = {}
    layers_crs: dict[str, object] = {}

    for gpkg in gpkg_paths:
        try:
            layer_names = fiona.listlayers(str(gpkg))
        except Exception as e:
            logger.warning(f"Cannot read layers from {gpkg}: {e}")
            continue

        for layer_name in layer_names:
            # Filter: keep only hydro-relevant layers
            # Extract BDOT10k code: "OT_SWRS_L" → "SWRS"
            parts = layer_name.split("_")
            is_ot = len(parts) >= 3 and parts[0] == "OT"
            layer_code = parts[1] if is_ot else layer_name
            if not layer_code.startswith(HYDRO_LAYER_PREFIXES):
                logger.debug(f"Skipping non-hydro layer: {layer_name}")
                continue
            try:
                gdf = gpd.read_file(gpkg, layer=layer_name)
                if gdf.empty:
                    continue
                layers_data.setdefault(layer_name, []).append(gdf)
                if layer_name not in layers_crs and gdf.crs is not None:
                    layers_crs[layer_name] = gdf.crs
            except Exception as e:
                logger.debug(f"Cannot read layer {layer_name} from {gpkg}: {e}")

    if not layers_data:
        logger.warning("No hydro data found in any input files")
        return None

    # Write merged layers to output
    output_path.parent.mkdir(parents=True, exist_ok=True)
    if output_path.exists():
        output_path.unlink()

    for layer_name, gdfs in layers_data.items():
        merged = gpd.GeoDataFrame(pd.concat(gdfs, ignore_index=True))
        crs = layers_crs.get(layer_name)
        if crs is not None:
            merged = merged.set_crs(crs)
        merged.to_file(output_path, layer=layer_name, driver="GPKG")

    total_features = sum(len(gdf) for gdfs in layers_data.values() for gdf in gdfs)
    logger.info(
        f"Merged {len(gpkg_paths)} hydro files → {output_path.name}: "
        f"{len(layers_data)} layers, {total_features} features"
    )
    return output_path


def fetch_landcover(
    root: Path,
    provider: str = "bdot10k",
    teryt: str | None = None,
    godlo: str | None = None,
    lat: float | None = None,
    lon: float | None = None,
    buffer_km: float = 5.0,
    year: int = 2018,
    skip_existing: bool = True,
    metadata_cache_path: Path | None = None,
) -> "LandCoverReport":
    """
    Download land cover data into the Kartograf store ``root``.

    Parameters
    ----------
    root : Path
        Kartograf store (``<cache>/kartograf``); a new or empty directory becomes one.
    provider : str
        Data provider: 'bdot10k' or 'corine' (default: 'bdot10k')
    teryt : str, optional
        4-digit TERYT code (county/powiat); BDOT10k only
    godlo : str, optional
        Sheet code (e.g., 'N-34-131-C-c-2-1')
    lat : float, optional
        Latitude (WGS84) - requires lon
    lon : float, optional
        Longitude (WGS84) - requires lat
    buffer_km : float
        Buffer radius in kilometers when using lat/lon; the area is the square around
        the point and BDOT10k covers every county it intersects
    year : int
        Reference year for CORINE data (default: 2018); not used for BDOT10k, whose
        ``year`` of Kartograf is the yearly archive
    skip_existing : bool
        Use a local version without a request (default: True); False fetches the
        files again (a new version, or the same one)
    metadata_cache_path : Path, optional
        SQLite file of the Kartograf metadata cache; none by default

    Returns
    -------
    kartograf.LandCoverReport
        ``files`` (one per county, sheet or area), ``failed`` and ``ok``

    Raises
    ------
    core.errors.ForbiddenError
        ``shared_store_read_only`` while ``HYDROGRAF_KARTOGRAF_ROOT`` is set: the
        shared store is Archiwista's to write (ADR-067).
    ValueError
        No area given.
    kartograf.KartografError
        A request that Kartograf refuses or a store that refuses the write; see
        ``utils.kartograf_store.describe_error``.
    """
    from kartograf import MetadataCache, download_landcover

    from utils.sheet_lookup import point_buffer_bbox

    refuse_shared_store()

    request: dict[str, Any]
    if teryt:
        request = {"teryt": teryt}
    elif godlo:
        request = {"sheet": godlo}
    elif lat is not None and lon is not None:
        logger.info(f"Finding area for point ({lat}, {lon}) with {buffer_km} km buffer")
        request = {"bbox": point_buffer_bbox(lat, lon, buffer_km)}
    else:
        raise ValueError(
            "one of --teryt, --sheet, or --latitude with --longitude is required"
        )
    if provider == "corine":
        request["year"] = year
    if not skip_existing:
        # Kartograf 0.14 has `update="force"`, a later one `force=True`
        named = "force" in inspect.signature(download_landcover).parameters
        request.update({"force": True} if named else {"update": "force"})

    return download_landcover(
        product=provider,
        root=root,
        cache=MetadataCache(metadata_cache_path) if metadata_cache_path else False,
        **request,
    )


def build_parser() -> Parser:
    """Return the parser of the script's command line."""
    parser = Parser(
        "download_landcover",
        tr(
            "Pobiera pokrycie terenu (BDOT10k albo CORINE) do magazynu Kartografa.",
            "Downloads land cover (BDOT10k or CORINE) into a Kartograf store.",
        ),
        examples=(
            "--teryt 1465 --check",
            "--latitude 52.23 --longitude 21.01 --buffer-km 5",
            "--latitude 52.23 --longitude 21.01 --provider corine --year 2018",
        ),
        check=tr(
            "pokaż, co zostałoby pobrane; niczego nie pobieraj",
            "show what would be downloaded; download nothing",
        ),
    )
    parser.section(
        tr(
            "obszar: powiat, arkusz albo punkt",
            "the area: a county, a sheet or a point",
        )
    )
    parser.option(
        "--teryt",
        tr("4-cyfrowy kod powiatu, np. 1465", "4-digit code of a county, 1465"),
        metavar="CODE",
    )
    parser.option(
        "--sheet",
        tr("godło arkusza, np. N-34-131-C-c-2-1", "sheet code, N-34-131-C-c-2-1"),
        metavar="CODE",
    )
    add_point(parser, required=False)
    parser.section(tr("dane", "the data"))
    parser.option(
        "--provider",
        tr(
            "bdot10k: baza topograficzna GUGiK; corine: klasyfikacja Copernicus",
            "bdot10k: GUGiK's topographic database; corine: Copernicus's "
            "classification",
        ),
        choices=("bdot10k", "corine"),
        default="bdot10k",
    )
    parser.option(
        "--year",
        tr("rok odniesienia CORINE", "reference year of CORINE"),
        kind=int,
        choices=(1990, 2000, 2006, 2012, 2018),
        default=2018,
    )
    parser.section(tr("pobieranie", "the download"))
    parser.option(
        "--root",
        tr(
            "magazyn Kartografa; nowy albo pusty katalog staje się magazynem",
            "the Kartograf store; a new or empty directory becomes one",
        ),
        kind=Path,
        default=store_dir(Path("../cache")),
    )
    add_metadata_cache(
        parser,
        tr(
            "plik SQLite metadanych Kartografa na dysku lokalnym, poza --root",
            "SQLite file of Kartograf's metadata on a local disk, outside --root",
        ),
    )
    parser.flag(
        "--force",
        tr(
            "pobierz pliki ponownie, choć są już w magazynie",
            "download the files again although the store has them",
        ),
    )
    parser.one_of("--teryt", "--sheet", "--latitude", required=True)
    return parser


def _run(args: argparse.Namespace) -> Result:
    if args.latitude is not None and args.longitude is None:
        raise missing_option("--longitude")
    area = args.teryt or args.sheet or f"{args.latitude}, {args.longitude}"
    if args.check:
        return Result(
            {"root": str(args.root), "provider": args.provider, "area": area},
            tr(
                f"Plan (--check): {args.provider} dla obszaru {area} do {args.root}",
                f"Plan (--check): {args.provider} of the area {area} into {args.root}",
            ),
        )

    start_time = time.time()
    report = fetch_landcover(
        root=args.root,
        provider=args.provider,
        teryt=args.teryt,
        godlo=args.sheet,
        lat=args.latitude,
        lon=args.longitude,
        buffer_km=args.buffer_km,
        year=args.year,
        skip_existing=not args.force,
        metadata_cache_path=args.metadata_cache_file,
    )
    logger.info(f"Time elapsed: {time.time() - start_time:.1f}s")
    items: list[dict[str, Any]] = []
    for item in report.files:
        logger.info(f"  {item.unit}: {item.file.path}")
        items.append({"id": item.unit, "status": "ok"})
    for failure in report.failed:
        logger.warning(f"  {failure.unit}: {failure.error}")
        items.append(
            {
                "id": failure.unit,
                "status": "failed",
                "code": failure.code,
                "message": failure.error,
            }
        )
    return Result(
        {
            "root": str(args.root),
            "provider": args.provider,
            "files": [str(item.file.path) for item in report.files],
        },
        tr(
            f"Pobrane pliki: {len(report.files)}, nieudane: {len(report.failed)}; "
            f"magazyn: {args.root}",
            f"Files downloaded: {len(report.files)}, failed: {len(report.failed)}; "
            f"store: {args.root}",
        ),
        status="ok" if report.ok else "partial" if report.files else "failed",
        items=items,
    )


def main(argv: Sequence[str] | None = None) -> None:
    """Run the land cover download script."""
    run(build_parser, _run, argv)


if __name__ == "__main__":
    main()
