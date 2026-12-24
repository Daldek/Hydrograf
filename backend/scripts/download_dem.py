r"""
Script to download DEM (Digital Elevation Model) data from GUGiK using Kartograf.

Downloads NMT data for a specified area (point + buffer), list of sheet codes,
or geometry file (SHP/GPKG) into the Kartograf store of the pipeline (ADR-061).

Kartograf API used here:
- DownloadManager(provider, root=<store>).download_sheets(sheets) -> DownloadResult
  (coarse PL-1992 codes expanded to 1:10000; ``files[sheet][i].path`` is the standard
  path of a sheet, new or already local; ``failed``, ``no_coverage`` and ``unverified``
  say the rest)
- find_sheets_for_geometry(filepath, target_scale, sheet_system=) -> tile selection
  from SHP/GPKG

The store is a directory of its own, ``<cache>/kartograf``: a store that holds foreign
files is refused (``conflict``), and a root that has the layout of a store and no
marker is ``store_unavailable`` (``kartograf store init --root DIR``). The newest
flight of each
sheet is used, partial or not, so border and coast sheets are kept; a plain directory
(``output_dir``) would leave out a sheet that has no full flight and refuse a second run
(ADR-061).

Usage
-----
    cd backend
    python -m scripts.download_dem --help
    python -m scripts.download_dem --latitude 52.23 --longitude 21.01 --check

Examples
--------
    # Download for area around point (5 km buffer)
    python -m scripts.download_dem \
        --latitude 52.23 --longitude 21.01 \
        --buffer-km 5 \
        --root ../cache/kartograf/ --metadata-cache-file ../cache/kartograf_meta.db

    # Download specific sheets
    python -m scripts.download_dem \
        --sheet N-34-131-C-c-2-1,N-34-131-C-c-2-2 \
        --root ../cache/kartograf/ --metadata-cache-file ../cache/kartograf_meta.db

    # Download tiles covering a geometry file
    python -m scripts.download_dem \
        --geometry ../data/boundary.gpkg \
        --root ../cache/kartograf/ --metadata-cache-file ../cache/kartograf_meta.db
"""

import argparse
import logging
import sys
import time
from collections.abc import Sequence
from dataclasses import dataclass, field
from pathlib import Path

from core.errors import NoDataError, SourceUnavailableError
from scripts._cli import Parser, Result, missing_option, run, tr
from scripts._options import add_metadata_cache, add_point, add_scale
from utils.kartograf_store import SHEET_SYSTEM, refuse_shared_store, store_dir

logger = logging.getLogger(__name__)


# The vertical datum of the NMT of Hydrograf; the 5 m NMT exists in this one only.
VERTICAL_CRS = "EVRF2007"


class NmtDownloadError(SourceUnavailableError):
    """The NMT is not downloaded, or not whole: the bootstrap cannot go on."""

    def __init__(self, cause: str) -> None:
        super().__init__("cli_download_failed", reason="download_failed", cause=cause)


@dataclass(frozen=True)
class NmtDownloadReport:
    """Wynik pobrania arkuszy NMT przez Kartograf.

    paths — sciezki standardowe (dowiazania do najnowszej kampanii w magazynie),
    pobrane teraz albo juz lokalne; no_coverage — godla bez danych w GUGiK (np. poza
    Polska, morze); unverified — godlo -> blad skorowidza, przy ktorym uzyto
    lokalnej kampanii bez sprawdzenia nowszej.
    """

    paths: list[Path]
    no_coverage: list[str] = field(default_factory=list)
    unverified: dict[str, str] = field(default_factory=dict)


def download_sheets(
    sheets: list[str],
    root: Path,
    metadata_cache_path: Path,
    skip_existing: bool = True,
    resolution: str = "5m",
) -> NmtDownloadReport:
    """
    Download NMT sheets into the Kartograf store ``root`` (newest flight of a sheet).

    Parameters
    ----------
    sheets : list[str]
        Sheet codes; PL-1992 codes coarser than 1:10000 are expanded by Kartograf.
    root : Path
        Kartograf store (``<cache>/kartograf``): the standard path of a sheet is
        ``<root>/nmt/pl_1992_<res>_evrf2007/<hierarchy>/<sheet>.asc`` and the versions
        are below ``versions/``. A new or empty directory becomes a store (Kartograf
        writes its marker); a directory that holds other files is refused.
    metadata_cache_path : Path
        SQLite file of Kartograf's MetadataCache. Keep it on a local disk
        (SQLite WAL is unreliable on network shares) and outside ``root``; its
        directory must exist.
    skip_existing : bool
        Use the local version of a sheet without a request (default: True); False
        fetches every sheet again (a new version, or the same one: ``update="force"``).
    resolution : str
        "1m" or "5m" (default: "5m").

    Returns
    -------
    NmtDownloadReport

    Raises
    ------
    core.errors.ForbiddenError
        ``shared_store_read_only`` while ``HYDROGRAF_KARTOGRAF_ROOT`` is set: the
        shared store is Archiwista's to write (ADR-067).
    NmtDownloadError
        Transport/service failures (full list of sheets), no coverage for
        every sheet, missing cache directory or a cache disabled by SQLite.
    kartograf.ParseError
        Invalid sheet code (raised before any download).
    kartograf.KartografError
        The store refuses the write: ``conflict`` (foreign files, a store inside a
        store) or ``store_unavailable`` (a layout without the marker); the hint of
        the error names the way out.
    """
    from kartograf import DownloadManager, GugikProvider, MetadataCache

    refuse_shared_store()

    if not sheets:
        raise NmtDownloadError("the list of NMT sheets is empty")

    if not metadata_cache_path.parent.is_dir():
        raise NmtDownloadError(
            "the directory of Kartograf's metadata cache does not exist: "
            f"{metadata_cache_path.parent}"
        )

    cache_errors: list[str] = []
    cache = MetadataCache(metadata_cache_path, on_disabled=cache_errors.append)
    provider = GugikProvider(
        vertical_crs=VERTICAL_CRS, resolution=resolution, cache=cache
    )
    manager = DownloadManager(provider, root=root)

    logger.info(f"Downloading {len(sheets)} sheets to {root} (ASC, OpenData)")
    result = manager.download_sheets(sheets, update=None if skip_existing else "force")
    # One file per sheet (the newest flight): downloaded now or already local.
    paths = [file.path for files in result.files.values() for file in files]

    errors = list(cache_errors)

    hard_failures = result.hard_failures
    if hard_failures:
        requested = len(paths) + len(result.failed)
        errors.append(
            f"{len(hard_failures)} of {requested} NMT sheets were not downloaded "
            f"(a failed transfer, not missing data): {', '.join(hard_failures)}"
        )

    if not paths:
        errors.append(
            f"GUGiK covers none of the sheets: {', '.join(result.no_coverage)}"
        )

    if errors:
        raise NmtDownloadError("; ".join(errors))

    if result.no_coverage:
        logger.warning(
            f"GUGiK does not cover {len(result.no_coverage)} sheets (left out): "
            f"{', '.join(result.no_coverage)}"
        )
    for godlo, error in result.unverified.items():
        logger.warning(
            f"{godlo}: the local flight is used, a newer one was not looked for "
            f"(the index does not answer: {error})"
        )

    logger.info(f"NMT: {len(paths)} sheets ready")
    return NmtDownloadReport(
        paths=paths,
        no_coverage=list(result.no_coverage),
        unverified=dict(result.unverified),
    )


def download_for_point(
    lat: float,
    lon: float,
    buffer_km: float,
    root: Path,
    metadata_cache_path: Path,
    scale: str = "1:10000",
    skip_existing: bool = True,
) -> NmtDownloadReport:
    """
    Download NMT data for area around a point.

    Parameters
    ----------
    lat : float
        Latitude (WGS84)
    lon : float
        Longitude (WGS84)
    buffer_km : float
        Buffer radius in kilometers
    root : Path
        Kartograf store (see download_sheets())
    scale : str
        Map scale (default "1:10000")
    skip_existing : bool
        Skip download if file already exists (default: True)

    Returns
    -------
    NmtDownloadReport
        See download_sheets()
    """
    # Import sheet lookup (local module)
    try:
        from utils.sheet_lookup import sheets_for_point_buffer
    except ImportError:
        # Try relative import for script execution
        sys.path.insert(0, str(Path(__file__).parent.parent))
        from utils.sheet_lookup import sheets_for_point_buffer

    logger.info(f"Finding sheets for point ({lat}, {lon}) with {buffer_km} km buffer")

    # Get list of sheets
    sheets = sheets_for_point_buffer(lat, lon, buffer_km, scale)

    logger.info(f"Found {len(sheets)} sheets to download:")
    for sheet in sheets:
        logger.info(f"  {sheet}")

    if not sheets:
        raise NmtDownloadError(f"no sheets for the point ({lat}, {lon})")

    return download_sheets(
        sheets, root, metadata_cache_path, skip_existing=skip_existing
    )


def download_for_geometry(
    geometry_path: Path,
    root: Path,
    metadata_cache_path: Path,
    scale: str = "1:10000",
    layer: str | None = None,
    skip_existing: bool = True,
) -> NmtDownloadReport:
    """
    Download NMT data for area covered by a geometry file (SHP/GPKG).

    Uses Kartograf's find_sheets_for_geometry() for precise tile selection
    based on per-feature bounding boxes (more efficient than overall bbox).

    Parameters
    ----------
    geometry_path : Path
        Path to SHP or GPKG file with geometries
    root : Path
        Kartograf store (see download_sheets())
    scale : str
        Map scale (default "1:10000")
    layer : str, optional
        Layer name in GPKG file (default: first layer)
    skip_existing : bool
        Skip download if file already exists (default: True)

    Returns
    -------
    NmtDownloadReport
        See download_sheets()
    """
    from kartograf import find_sheets_for_geometry

    logger.info(f"Finding sheets for geometry: {geometry_path}")
    if layer:
        logger.info(f"Layer: {layer}")

    sheets = find_sheets_for_geometry(
        geometry_path, target_scale=scale, layer=layer, sheet_system=SHEET_SYSTEM
    )

    logger.info(f"Found {len(sheets)} sheets for geometry:")
    for sheet in sheets:
        logger.info(f"  {sheet}")

    if not sheets:
        raise NmtDownloadError(f"no sheets for the geometry {geometry_path}")

    return download_sheets(
        sheets, root, metadata_cache_path, skip_existing=skip_existing
    )


def build_parser() -> Parser:
    """Return the parser of the script's command line."""
    store = "--metadata-cache-file ../cache/kartograf_meta.db"
    parser = Parser(
        "download_dem",
        tr(
            "Pobiera arkusze NMT z GUGiK do magazynu Kartografa.",
            "Downloads NMT sheets from GUGiK into a Kartograf store.",
        ),
        examples=(
            "--latitude 52.23 --longitude 21.01 --buffer-km 5 --check",
            f"--sheet N-34-131-C-c-2-1,N-34-131-C-c-2-2 {store}",
            f"--geometry ../data/boundary.gpkg {store}",
        ),
        check=tr(
            "pokaż arkusze do pobrania; niczego nie pobieraj",
            "show the sheets to download; download nothing",
        ),
        old_check=("--dry-run",),
    )
    parser.section(
        tr(
            "obszar: punkt, arkusze albo plik",
            "the area: a point, sheets or a file",
        )
    )
    add_point(parser, required=False)
    parser.many(
        "--sheet",
        tr("godła arkuszy, np. N-34-131-C-c-2-1", "sheet codes, N-34-131-C-c-2-1"),
        old=("--sheets",),
        metavar="CODE",
    )
    parser.option(
        "--geometry",
        tr(
            "plik SHP/GPKG, który wskazuje arkusze",
            "SHP/GPKG file that selects the sheets",
        ),
        kind=Path,
        exists=True,
    )
    parser.option(
        "--layer",
        tr(
            "warstwa pliku GPKG (domyślnie pierwsza)",
            "layer of the GPKG file (default: the first)",
        ),
    )
    add_scale(parser)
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
            "plik SQLite metadanych Kartografa na dysku lokalnym, poza --root "
            "(potrzebny do pobrania)",
            "SQLite file of Kartograf's metadata on a local disk, outside --root "
            "(needed to download)",
        ),
    )
    parser.flag(
        "--force",
        tr(
            "pobierz arkusze ponownie, choć są już w magazynie",
            "download the sheets again although the store has them",
        ),
        old=("--no-skip-existing",),
    )
    parser.one_of("--latitude", "--sheet", "--geometry", required=True)
    return parser


def _sheets(args: argparse.Namespace) -> list[str]:
    """Return the sheets of the area the options give."""
    if args.sheet:
        return list(args.sheet)
    if args.geometry:
        from kartograf import find_sheets_for_geometry

        return find_sheets_for_geometry(
            args.geometry,
            target_scale=args.scale,
            layer=args.layer,
            sheet_system=SHEET_SYSTEM,
        )
    from utils.sheet_lookup import sheets_for_point_buffer

    return sheets_for_point_buffer(
        args.latitude, args.longitude, args.buffer_km, args.scale
    )


def _run(args: argparse.Namespace) -> Result:
    if args.latitude is not None and args.longitude is None:
        raise missing_option("--longitude")
    if not args.check and args.metadata_cache_file is None:
        raise missing_option("--metadata-cache-file")
    sheets = _sheets(args)
    if not sheets:
        raise NoDataError("no_sheets", reason="no_sheets")
    if args.check:
        listed = ", ".join(sheets)
        return Result(
            {"root": str(args.root), "sheets": sheets},
            tr(
                f"Plan (--check): arkusze NMT ({len(sheets)}): {listed}",
                f"Plan (--check): NMT sheets ({len(sheets)}): {listed}",
            ),
        )

    start_time = time.time()
    report = download_sheets(
        sheets, args.root, args.metadata_cache_file, skip_existing=not args.force
    )
    logger.info(f"Time elapsed: {time.time() - start_time:.1f}s")
    return Result(
        {
            "root": str(args.root),
            "sheets": sheets,
            "files": [str(path) for path in report.paths],
            "no_coverage": report.no_coverage,
            "unverified": sorted(report.unverified),
        },
        tr(
            f"Arkusze NMT gotowe: {len(report.paths)}, bez pokrycia: "
            f"{len(report.no_coverage)}; magazyn: {args.root}",
            f"NMT sheets ready: {len(report.paths)}, without coverage: "
            f"{len(report.no_coverage)}; store: {args.root}",
        ),
    )


def main(argv: Sequence[str] | None = None) -> None:
    """Run the DEM download script."""
    run(build_parser, _run, argv)


if __name__ == "__main__":
    main()
