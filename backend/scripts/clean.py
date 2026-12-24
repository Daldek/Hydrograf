"""
Clean generated data for fresh bootstrap regeneration.

Removes processed rasters, frontend assets, MVT tiles, and optionally
database tables and download caches — preparing a clean slate for re-running
the bootstrap pipeline.

Usage:
    cd backend

    # The plan of a standard clean (processed data only, keeps caches), then the clean
    python -m scripts.clean --check
    python -m scripts.clean

    # Full clean (including the download caches: the big products of the Kartograf
    # store and the old cache/nmt, cache/bdot10k and cache/soil_hsg of Kartograf 0.7.0)
    python -m scripts.clean --include-cache

    # Nuclear clean (everything + database reset)
    python -m scripts.clean --all

    # Clean specific components only
    python -m scripts.clean --only rasters,tiles,overlays

    # Without a question, as without a terminal
    python -m scripts.clean --yes
"""

import argparse
import logging
import os
import shutil
import stat
import sys
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

from scripts._cli import Parser, Remark, Result, confirm, run, tr
from utils.kartograf_store import METADATA_CACHE_NAME, shared_store_root, store_dir

logger = logging.getLogger(__name__)

PROJECT_ROOT = Path(__file__).resolve().parent.parent.parent
BACKEND_DIR = PROJECT_ROOT / "backend"
FRONTEND_DIR = PROJECT_ROOT / "frontend"
DEFAULT_DATA_DIR = PROJECT_ROOT / "data"
DEFAULT_CACHE_DIR = PROJECT_ROOT / "cache"
KARTOGRAF_META_GLOB = f"{METADATA_CACHE_NAME}*"

# What a cache clean removes from the Kartograf store: the large products that Kartograf
# fetches again (ADR-061). The HSG raster of Poland (``hsg/``) and its SoilGrids inputs
# (``soil/``) stay: small, Poland-wide and reusable. The marker of the store stays too,
# so what is left is still a valid store. A store shared with other producers
# (``HYDROGRAF_KARTOGRAF_ROOT``, ADR-066) is not Hydrograf's to empty: it stays whole.
STORE_PRODUCTS_REMOVED = ("nmt", "landcover")
STORE_PRODUCTS_KEPT = ("hsg", "soil")

# The cache of Kartograf 0.7.0, before its store (ADR-061): NMT sheets, BDOT10k packages
# and the HSG raster of Poland, each in a directory of its own under the cache
# directory. Nothing reads them any more and there is no data migration, so the cache
# clean removes them too, whole, once; they are not a separate component.
LEGACY_CACHE_DIRS = ("nmt", "bdot10k", "soil_hsg")

# Components and what they remove
COMPONENTS = [
    "rasters",
    "hydro",
    "boundary",
    "overlays",
    "tiles",
    "geojson",
    "db",
    "cache",
]

# Tables truncated during DB cleanup. soil_hsg included because bootstrap
# re-imports it from the HSG raster of the Kartograf store (which is preserved).
DB_TABLES = [
    "sewer_network",
    "sewer_nodes",
    "stream_catchments",
    "stream_network",
    "bdot_streams",
    "depressions",
    "land_cover",
    "soil_hsg",
]


def dir_size(path: Path) -> int:
    """Total size of directory in bytes."""
    if not path.exists():
        return 0
    if path.is_file():
        return path.stat().st_size
    return sum(f.stat().st_size for f in path.rglob("*") if f.is_file())


def fmt_size(size_bytes: int) -> str:
    """Format size in human-readable units."""
    if size_bytes < 1024:
        return f"{size_bytes} B"
    if size_bytes < 1024 * 1024:
        return f"{size_bytes / 1024:.1f} KB"
    if size_bytes < 1024 * 1024 * 1024:
        return f"{size_bytes / (1024 * 1024):.1f} MB"
    return f"{size_bytes / (1024 * 1024 * 1024):.2f} GB"


def count_files(path: Path) -> int:
    """Count files in directory recursively."""
    if not path.exists():
        return 0
    return sum(1 for f in path.rglob("*") if f.is_file())


def force_rmtree(path: Path) -> None:
    """shutil.rmtree with permission fix for rootless Docker UID remapping."""

    def _on_error(_func, _path, _exc_info):
        os.chmod(_path, stat.S_IRWXU)
        _func(_path)

    shutil.rmtree(path, onerror=_on_error)


def remove_dir(path: Path, dry_run: bool = False) -> tuple[int, int]:
    """Remove directory contents (not the directory itself).

    Returns (files_removed, bytes_freed). Keeps the top-level directory intact,
    which matters when it is a Docker volume mount point that cannot be removed
    and re-created.
    """
    if not path.exists():
        return 0, 0
    n_files = count_files(path)
    size = dir_size(path)
    if not dry_run:
        for child in path.iterdir():
            if child.is_dir():
                force_rmtree(child)
            else:
                child.unlink()
    return n_files, size


def remove_tree(path: Path, dry_run: bool = False) -> tuple[int, int]:
    """Remove a directory with its contents, return (files_removed, bytes_freed)."""
    n_files, size = remove_dir(path, dry_run)
    if not dry_run and path.exists():
        path.rmdir()
    return n_files, size


def remove_files_by_glob(
    directory: Path,
    pattern: str,
    dry_run: bool = False,
) -> tuple[int, int]:
    """Remove files matching glob pattern, return (files_removed, bytes_freed)."""
    if not directory.exists():
        return 0, 0
    files = list(directory.glob(pattern))
    n_files = len(files)
    size = sum(f.stat().st_size for f in files if f.is_file())
    if not dry_run:
        for f in files:
            if f.is_file():
                f.unlink()
            elif f.is_dir():
                force_rmtree(f)
    return n_files, size


def clean_rasters(data_dir: Path, dry_run: bool) -> tuple[int, int]:
    """Remove processed DEM rasters (TIF files and VRT)."""
    nmt_dir = data_dir / "nmt"
    if not nmt_dir.exists():
        return 0, 0

    total_files = 0
    total_size = 0

    # Remove .tif intermediates
    n, s = remove_files_by_glob(nmt_dir, "*.tif", dry_run)
    total_files += n
    total_size += s

    # Remove VRT
    n, s = remove_files_by_glob(nmt_dir, "*.vrt", dry_run)
    total_files += n
    total_size += s

    return total_files, total_size


def clean_hydro(data_dir: Path, dry_run: bool) -> tuple[int, int]:
    """Remove merged BDOT10k hydro data."""
    hydro_dir = data_dir / "hydro"
    return remove_dir(hydro_dir, dry_run)


def clean_boundary(data_dir: Path, dry_run: bool) -> tuple[int, int]:
    """Remove uploaded boundary files."""
    boundary_dir = data_dir / "boundary"
    return remove_dir(boundary_dir, dry_run)


def clean_overlays(dry_run: bool) -> tuple[int, int]:
    """Remove frontend overlay PNGs, JSONs, and DEM tile pyramid."""
    data_dir = FRONTEND_DIR / "data"
    if not data_dir.exists():
        return 0, 0

    total_files = 0
    total_size = 0

    # PNG overlays
    for pattern in ["*.png", "*.json"]:
        n, s = remove_files_by_glob(data_dir, pattern, dry_run)
        total_files += n
        total_size += s

    # DEM tile pyramid
    dem_tiles = data_dir / "dem_tiles"
    if dem_tiles.exists():
        n, s = remove_dir(dem_tiles, dry_run)
        total_files += n
        total_size += s

    return total_files, total_size


def clean_geojson(dry_run: bool) -> tuple[int, int]:
    """Remove exported GeoJSON files from frontend/data."""
    data_dir = FRONTEND_DIR / "data"
    return remove_files_by_glob(data_dir, "*.geojson", dry_run)


def clean_tiles(dry_run: bool) -> tuple[int, int]:
    """Remove MVT vector tiles and mbtiles."""
    tiles_dir = FRONTEND_DIR / "tiles"
    return remove_dir(tiles_dir, dry_run)


def _store_products_removed(cache_dir: Path) -> list[Path]:
    """Directories of the store that the cache clean removes; none of a shared store."""
    if shared_store_root() is not None:
        return []
    store = store_dir(cache_dir)
    return [store / product for product in STORE_PRODUCTS_REMOVED]


def clean_cache(cache_dir: Path, dry_run: bool) -> tuple[int, int]:
    """Remove download caches (NMT, BDOT10k) of the Kartograf store.

    Keeps the HSG raster of Poland and its inputs (small, Poland-wide). Removes also
    the directories of the cache of Kartograf 0.7.0 (``LEGACY_CACHE_DIRS``), which
    nothing reads any more. A shared store (ADR-066) keeps everything: only the
    metadata cache and the old directories of Hydrograf go.
    """
    total_files = 0
    total_size = 0
    store = store_dir(cache_dir)

    # NMT and BDOT10k of the Kartograf store (the biggest part of the cache)
    for product_dir in _store_products_removed(cache_dir):
        if product_dir.exists():
            n, s = remove_dir(product_dir, dry_run)
            total_files += n
            total_size += s

    # Kartograf's MetadataCache (SQLite, WAL, SHM): it describes the files removed above
    n, s = remove_files_by_glob(cache_dir, KARTOGRAF_META_GLOB, dry_run)
    total_files += n
    total_size += s

    # Cache directories of Kartograf 0.7.0 (nmt, bdot10k, soil_hsg): dead, removed whole
    for name in LEGACY_CACHE_DIRS:
        n, s = remove_tree(cache_dir / name, dry_run)
        total_files += n
        total_size += s

    if shared_store_root() is not None:
        logger.info(f"  (the shared store {store} stays as it is, ADR-066)")
    # HSG intentionally NOT removed (small, Poland-wide, reusable)
    elif any((store / product).exists() for product in STORE_PRODUCTS_KEPT):
        logger.info("  (hsg/ and soil/ of the store stay: small, Poland-wide)")

    return total_files, total_size


def clean_db(dry_run: bool) -> int:
    """Truncate all pipeline data tables. Returns number of tables cleaned."""
    sys.path.insert(0, str(BACKEND_DIR))

    try:
        from core.database import get_engine
    except Exception as e:
        logger.warning(f"No connection to the database: {e}")
        return 0

    try:
        from sqlalchemy import text

        engine = get_engine()
        cleaned = 0
        with engine.connect() as conn:
            for table in DB_TABLES:
                try:
                    result = conn.execute(
                        text(f"SELECT COUNT(*) FROM {table}")  # noqa: S608 — table names from hardcoded DB_TABLES, not user input
                    )
                    count = result.scalar()
                    if count == 0:
                        logger.info(f"  {table}: empty")
                        continue

                    if not dry_run:
                        conn.execute(text(f"TRUNCATE TABLE {table} CASCADE"))  # noqa: S608 — table names from hardcoded DB_TABLES, not user input
                    logger.info(
                        f"  {table}: {count} rows "
                        f"{'removed' if not dry_run else '(not removed)'}"
                    )
                    cleaned += 1
                except Exception as e:
                    logger.warning(f"  {table}: {e}")

            if not dry_run:
                conn.commit()

        return cleaned
    except Exception as e:
        logger.warning(f"The database was not cleaned: {e}")
        return 0


def build_plan(
    components: list[str],
    data_dir: Path,
    cache_dir: Path,
) -> list[dict[str, Any]]:
    """Build a plan of what will be cleaned, with sizes."""
    plan = []

    if "rasters" in components:
        nmt_dir = data_dir / "nmt"
        plan.append(
            {
                "name": tr("Rastry NMT", "NMT rasters"),
                "component": "rasters",
                "path": str(nmt_dir),
                "files": count_files(nmt_dir) if nmt_dir.exists() else 0,
                "size": dir_size(nmt_dir),
            }
        )

    if "hydro" in components:
        hydro_dir = data_dir / "hydro"
        plan.append(
            {
                "name": tr("Dane hydro BDOT10k", "BDOT10k hydro data"),
                "component": "hydro",
                "path": str(hydro_dir),
                "files": count_files(hydro_dir) if hydro_dir.exists() else 0,
                "size": dir_size(hydro_dir),
            }
        )

    if "boundary" in components:
        boundary_dir = data_dir / "boundary"
        plan.append(
            {
                "name": tr("Pliki granic", "Boundary files"),
                "component": "boundary",
                "path": str(boundary_dir),
                "files": count_files(boundary_dir) if boundary_dir.exists() else 0,
                "size": dir_size(boundary_dir),
            }
        )

    if "overlays" in components:
        overlay_dir = FRONTEND_DIR / "data"
        png_files = list(overlay_dir.glob("*.png")) if overlay_dir.exists() else []
        json_files = list(overlay_dir.glob("*.json")) if overlay_dir.exists() else []
        dem_tiles = overlay_dir / "dem_tiles" if overlay_dir.exists() else None
        size = sum(f.stat().st_size for f in png_files + json_files)
        n = len(png_files) + len(json_files)
        if dem_tiles and dem_tiles.exists():
            size += dir_size(dem_tiles)
            n += count_files(dem_tiles)
        plan.append(
            {
                "name": tr("Obrazy PNG/JSON i kafelki NMT", "Images and DEM tiles"),
                "component": "overlays",
                "path": str(overlay_dir),
                "files": n,
                "size": size,
            }
        )

    if "geojson" in components:
        data_dir_fe = FRONTEND_DIR / "data"
        geojson_files = (
            list(data_dir_fe.glob("*.geojson")) if data_dir_fe.exists() else []
        )
        plan.append(
            {
                "name": tr("Eksporty GeoJSON", "GeoJSON exports"),
                "component": "geojson",
                "path": str(data_dir_fe),
                "files": len(geojson_files),
                "size": sum(f.stat().st_size for f in geojson_files),
            }
        )

    if "tiles" in components:
        tiles_dir = FRONTEND_DIR / "tiles"
        plan.append(
            {
                "name": tr("Kafelki MVT", "MVT tiles"),
                "component": "tiles",
                "path": str(tiles_dir),
                "files": count_files(tiles_dir) if tiles_dir.exists() else 0,
                "size": dir_size(tiles_dir),
            }
        )

    if "db" in components:
        plan.append(
            {
                "name": tr("Tabele bazy danych", "Tables of the database"),
                "component": "db",
                "path": "PostgreSQL",
                "files": len(DB_TABLES),
                "size": 0,  # unknown without query
            }
        )

    if "cache" in components:
        removed = _store_products_removed(cache_dir)
        removed += [cache_dir / name for name in LEGACY_CACHE_DIRS]
        meta_files = list(cache_dir.glob(KARTOGRAF_META_GLOB))
        size = sum(dir_size(p) for p in removed) + sum(
            f.stat().st_size for f in meta_files
        )
        n = sum(count_files(p) for p in removed) + len(meta_files)
        plan.append(
            {
                "name": tr("Cache pobrań (NMT, BDOT10k)", "Downloads (NMT, BDOT10k)"),
                "component": "cache",
                "path": str(cache_dir),
                "files": n,
                "size": size,
            }
        )

    return plan


def execute_clean(
    components: list[str],
    data_dir: Path,
    cache_dir: Path,
    dry_run: bool,
) -> dict[str, Any]:
    """Execute cleanup, return summary."""
    results = {}
    total_files = 0
    total_size = 0

    if "rasters" in components:
        n, s = clean_rasters(data_dir, dry_run)
        results["rasters"] = (n, s)
        total_files += n
        total_size += s
        logger.info(f"NMT rasters: {n} files, {fmt_size(s)}")

    if "hydro" in components:
        n, s = clean_hydro(data_dir, dry_run)
        results["hydro"] = (n, s)
        total_files += n
        total_size += s
        logger.info(f"Hydro data: {n} files, {fmt_size(s)}")

    if "boundary" in components:
        n, s = clean_boundary(data_dir, dry_run)
        results["boundary"] = (n, s)
        total_files += n
        total_size += s
        logger.info(f"Boundary files: {n} files, {fmt_size(s)}")

    if "overlays" in components:
        n, s = clean_overlays(dry_run)
        results["overlays"] = (n, s)
        total_files += n
        total_size += s
        logger.info(f"Overlays: {n} files, {fmt_size(s)}")

    if "geojson" in components:
        n, s = clean_geojson(dry_run)
        results["geojson"] = (n, s)
        total_files += n
        total_size += s
        logger.info(f"GeoJSON: {n} files, {fmt_size(s)}")

    if "tiles" in components:
        n, s = clean_tiles(dry_run)
        results["tiles"] = (n, s)
        total_files += n
        total_size += s
        logger.info(f"MVT tiles: {n} files, {fmt_size(s)}")

    if "db" in components:
        cleaned = clean_db(dry_run)
        results["db"] = (cleaned, 0)
        logger.info(f"Database: {cleaned} tables emptied")

    if "cache" in components:
        n, s = clean_cache(cache_dir, dry_run)
        results["cache"] = (n, s)
        total_files += n
        total_size += s
        logger.info(f"Downloads: {n} files, {fmt_size(s)}")

    return {
        "results": results,
        "total_files": total_files,
        "total_size": total_size,
    }


def build_parser() -> Parser:
    """Build the command line parser."""
    parser = Parser(
        "clean",
        tr(
            "Usuwa wygenerowane dane przed nowym uruchomieniem scripts.bootstrap.",
            "Removes the generated data before a new run of scripts.bootstrap.",
        ),
        more=tr(
            "Bez opcji zakresu usuwa rastry, dane hydro, granice, obrazy, GeoJSON i "
            "kafelki; cache i baza zostają.",
            "Without an option of the scope it removes the rasters, the hydro data, "
            "the boundaries, the images, the GeoJSON exports and the tiles; the "
            "downloads and the database stay.",
        ),
        examples=("--check", "--only rasters,tiles", "--all --yes"),
        check=tr(
            "pokaż, co zostałoby usunięte; niczego nie usuwaj",
            "show what would be removed; remove nothing",
        ),
        old_check=("--dry-run",),
    )
    parser.section(tr("zakres", "scope"))
    parser.switch(
        "--all",
        tr("wszystko: dane, cache i tabele bazy", "all: data, downloads and tables"),
    )
    parser.switch(
        "--include-cache",
        tr(
            "także cache pobrań (NMT, BDOT10k)",
            "the cached downloads too (NMT, BDOT10k)",
        ),
    )
    parser.switch(
        "--include-db",
        tr("także tabele bazy (TRUNCATE)", "the tables of the database too (TRUNCATE)"),
    )
    parser.many(
        "--only",
        tr(
            "tylko te części: rasters (rastry NMT), hydro (dane BDOT10k), boundary "
            "(granice), overlays (obrazy i kafelki NMT), tiles (kafelki MVT), geojson "
            "(eksporty), db (tabele), cache (pobrania)",
            "these parts alone: rasters (NMT), hydro (BDOT10k), boundary (the area), "
            "overlays (images and DEM tiles), tiles (MVT), geojson (exports), db "
            "(tables), cache (downloads)",
        ),
        choices=COMPONENTS,
        metavar="PART",
    )
    parser.section(tr("miejsca", "places"))
    parser.option(
        "--output-dir",
        tr("katalog danych", "directory of the data"),
        old=("--output",),
        short="-o",
        kind=Path,
        default=DEFAULT_DATA_DIR,
    )
    parser.option(
        "--cache-dir",
        tr("katalog cache", "directory of the downloads"),
        kind=Path,
        default=DEFAULT_CACHE_DIR,
    )
    parser.flag(
        "--yes",
        tr("nie pytaj o potwierdzenie", "do not ask for a confirmation"),
        old=("-y",),
    )
    return parser


def _components(args: argparse.Namespace) -> list[str]:
    if args.only:
        return list(args.only)
    if args.all:
        return list(COMPONENTS)
    # Default: processed data only (no cache, no db)
    components = ["rasters", "hydro", "boundary", "overlays", "geojson", "tiles"]
    if args.include_cache:
        components.append("cache")
    if args.include_db:
        components.append("db")
    return components


def _plan_lines(plan: list[dict[str, Any]]) -> list[str]:
    lines = [
        f"  {item['name']:<30} {item['files']:>6}  "
        f"{fmt_size(item['size']) if item['size'] > 0 else '—':>10}"
        for item in plan
        if item["files"] > 0
    ]
    files, size = sum(i["files"] for i in plan), sum(i["size"] for i in plan)
    total = tr(f"Razem plików: {files}", f"Files in all: {files}")
    return [*lines, f"  {total}, {fmt_size(size)}"]


def _run(args: argparse.Namespace) -> Result:
    data_dir, cache_dir = args.output_dir, args.cache_dir
    components = _components(args)
    plan = build_plan(components, data_dir, cache_dir)
    parts = [
        {
            "part": item["component"],
            "path": item["path"],
            "files": item["files"],
            "size_bytes": item["size"],
        }
        for item in plan
    ]
    if sum(item["files"] for item in plan) == 0:
        return Result(
            {"parts": parts, "removed": []},
            tr("Nie ma nic do usunięcia.", "There is nothing to remove."),
        )
    lines = "\n".join(_plan_lines(plan))
    remarks = []
    if "cache" not in components and (kept := dir_size(cache_dir)) > 0:
        size = fmt_size(kept)
        remarks.append(
            Remark(
                "downloads_kept",
                f"cache pobrań zostaje ({size}); usuwa go --include-cache",
                f"the downloads stay ({size}); --include-cache removes them",
            )
        )
    if args.check:
        title = tr("Plan (--check), do usunięcia:", "Plan (--check), to remove:")
        return Result({"parts": parts, "removed": []}, f"{title}\n{lines}", remarks)

    print(f"{tr('Do usunięcia:', 'To remove:')}\n{lines}")
    if not confirm(tr("Kontynuować? [t/N]", "Continue? [y/N]"), yes=args.yes):
        return Result(
            {"parts": parts, "removed": []},
            tr("Przerwano, nic nie usunięto.", "Stopped, nothing was removed."),
        )
    t0 = time.time()
    summary = execute_clean(components, data_dir, cache_dir, dry_run=False)
    logger.info("Done in %.1fs", time.time() - t0)
    files, size = summary["total_files"], fmt_size(summary["total_size"])
    return Result(
        {"parts": parts, "removed": sorted(summary["results"])},
        tr(f"Usunięto plików: {files}, {size}", f"Files removed: {files}, {size}"),
        remarks,
    )


def main(argv: Sequence[str] | None = None) -> None:
    """Run the cleanup."""
    run(build_parser, _run, argv)


if __name__ == "__main__":
    main()
