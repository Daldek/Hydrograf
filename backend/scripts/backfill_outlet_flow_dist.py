"""
Backfill stream_catchments.outlet_flow_dist_m.

Samples the stream_distance raster at ST_EndPoint(longest_flow_path_geom)
(both in EPSG:2180). Rows without a path geometry get max_flow_dist_m
(single-cell catchments -> internal hydraulic length 0). Idempotent.
"""

import argparse
import logging
import math
import time
from collections.abc import Sequence
from pathlib import Path

from sqlalchemy import text

from core.config import get_settings
from core.database import get_db_session
from core.db_bulk import override_statement_timeout
from core.watershed_service import sample_stream_distance
from scripts._cli import Parser, Result, missing_option, run, tr

logger = logging.getLogger(__name__)

CELL_TOLERANCE_M = 2.5


def build_parser() -> Parser:
    """Return the parser of the script's command line."""
    parser = Parser(
        "backfill_outlet_flow_dist",
        tr(
            "Uzupełnia odległość spływu u ujścia zlewni cząstkowych.",
            "Fills the flow distance at the outlet of the sub-catchments.",
        ),
        examples=(
            "--check",
            "--input-file ../data/nmt/dem_mosaic_04b_stream_distance.tif",
        ),
        check=tr(
            "policz; niczego nie zapisuj w bazie",
            "compute; do not update the database",
        ),
        old_check=("--dry-run",),
    )
    parser.option(
        "--input-file",
        tr(
            "raster odległości spływu stream_distance (domyślnie raster API)",
            "the raster of the flow distance, stream_distance (default: the API's)",
        ),
        old=("--raster",),
        kind=Path,
        exists=True,
    )
    return parser


def _run(args: argparse.Namespace) -> Result:
    raster_path = args.input_file or get_settings().resolve_stream_distance_path()
    if not raster_path:
        raise missing_option("--input-file")

    t0 = time.time()
    with get_db_session() as db, override_statement_timeout(db, timeout_s=600):
        rows = db.execute(
            text("""
            SELECT id, max_flow_dist_m,
                   ST_X(ST_EndPoint(longest_flow_path_geom)) AS x,
                   ST_Y(ST_EndPoint(longest_flow_path_geom)) AS y
            FROM stream_catchments
        """)
        ).fetchall()

        with_geom = [r for r in rows if r.x is not None and r.y is not None]
        without_geom = [r for r in rows if r.x is None or r.y is None]

        samples = sample_stream_distance(
            [(r.x, r.y) for r in with_geom], str(raster_path)
        )

        updates = []
        nan_fallbacks = 0
        for r, dist in zip(with_geom, samples, strict=True):
            if math.isnan(dist):
                dist = r.max_flow_dist_m
                nan_fallbacks += 1
            updates.append({"id": r.id, "v": dist})
        for r in without_geom:
            updates.append({"id": r.id, "v": r.max_flow_dist_m})

        logger.info(
            f"{len(rows)} rows: {len(with_geom)} sampled "
            f"({nan_fallbacks} NaN fallbacks), "
            f"{len(without_geom)} without geometry"
        )

        document = {
            "rows": len(rows),
            "sampled": len(with_geom),
            "nan_fallbacks": nan_fallbacks,
        }
        if args.check:
            return Result(
                document,
                tr(
                    f"Plan (--check): wierszy {len(rows)}",
                    f"Plan (--check): {len(rows)} rows",
                ),
            )

        db.execute(
            text("UPDATE stream_catchments SET outlet_flow_dist_m = :v WHERE id = :id"),
            updates,
        )
        db.commit()

        nulls = db.execute(
            text(
                "SELECT COUNT(*) FROM stream_catchments "
                "WHERE outlet_flow_dist_m IS NULL"
            )
        ).scalar()
        inflated = db.execute(
            text(
                "SELECT COUNT(*) FROM stream_catchments "
                "WHERE outlet_flow_dist_m > max_flow_dist_m + :tol"
            ),
            {"tol": CELL_TOLERANCE_M},
        ).scalar()
        logger.info(
            f"NULL remaining: {nulls}, "
            f"outlet > max_flow_dist (+{CELL_TOLERANCE_M}m): {inflated}"
        )
        if nulls or inflated:
            logger.warning("Anomalies after the backfill: check the data")
        logger.info(f"Done in {time.time() - t0:.1f}s")
    return Result(
        document,
        tr(f"Uzupełnione wiersze: {len(rows)}", f"Rows filled: {len(rows)}"),
    )


def main(argv: Sequence[str] | None = None) -> None:
    """Run the backfill of outlet_flow_dist_m."""
    run(build_parser, _run, argv)


if __name__ == "__main__":
    main()
