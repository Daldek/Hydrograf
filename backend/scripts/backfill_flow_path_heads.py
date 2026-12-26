"""
Backfill the flow path heads, overland segments and stream heads of stream_catchments.

Fills flow_path_head_elev_m, overland_length_m, overland_drop_m and
stream_head_elev_m (migration 004) of the sub-catchments already in the database,
from the rasters that their run of process_dem saved with save_intermediates
(``<stem>_02_filled.tif``, ``_03_flowdir``, ``_04_flowacc``, ``_04b_stream_distance``
and the label raster ``<stem>_10_subcatchments_<threshold>.tif`` of each threshold),
without running the pipeline again. The values are the ones the pipeline computes
(process_dem._enrich_catchments_with_flow_paths). The head of a sub-catchment's
longest flow path is the first vertex of its longest_flow_path_geom; a row whose
head does not lie in its own label or whose flow distance there differs from
max_flow_dist_m means that the rasters are not those of the data, and the run
stops before it writes anything. Idempotent.

Usage
-----
    cd backend
    python -m scripts.backfill_flow_path_heads --input-file ../data/nmt/dem_mosaic.tif
    python -m scripts.backfill_flow_path_heads --input-file ... \
        --thresholds-m2 10000 --check
"""

import argparse
import logging
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any

import numpy as np
from sqlalchemy import text

from core.cell_parameters import d8_from_saved_flowdir, overland_segments
from core.database import get_db_session
from core.db_bulk import override_statement_timeout
from core.raster_io import read_raster
from scripts._cli import Parser, Result, refused, run, tr
from scripts.process_dem import (
    _get_transform,
    _per_label_argmax,
    _stream_head_cells,
    load_hydrology_intermediates,
)

logger = logging.getLogger(__name__)

# Agreement of the saved flow distance (float32) with max_flow_dist_m [m]
FLOW_DIST_TOLERANCE_M = 0.05

_UPDATE = text(
    "UPDATE stream_catchments SET flow_path_head_elev_m = :head, "
    "overland_length_m = :length, overland_drop_m = :drop, "
    "stream_head_elev_m = :stream WHERE id = :id"
)


def head_cells(rows: list[Any], metadata: dict[str, Any]) -> np.ndarray:
    """Return the flat index of the head of each row's longest flow path.

    The head is the cell under the first vertex of longest_flow_path_geom
    (``x``, ``y``); -1 for a row without that geometry or off the grid.

    Parameters
    ----------
    rows : list
        Rows with ``x`` and ``y``.
    metadata : dict
        Grid metadata (transform, nrows, ncols).

    Returns
    -------
    np.ndarray
        Flat indices, one per row.
    """
    nrows, ncols = metadata["nrows"], metadata["ncols"]
    inverse = ~_get_transform(metadata, (nrows, ncols))
    heads = np.full(len(rows), -1, dtype=np.intp)
    for i, row in enumerate(rows):
        if row.x is None or row.y is None:
            continue
        col_f, row_f = inverse @ (row.x, row.y)
        r, c = int(np.floor(row_f)), int(np.floor(col_f))
        if 0 <= r < nrows and 0 <= c < ncols:
            heads[i] = r * ncols + c
    return heads


def farthest_cells(
    labels: list[int],
    flat_labels: np.ndarray,
    flat_dist: np.ndarray,
) -> dict[int, int]:
    """Return the farthest cell (largest flow distance) of each of ``labels``."""
    if not labels:
        return {}
    cells = np.flatnonzero(np.isin(flat_labels, labels))
    if cells.size == 0:
        return {}
    max_label = int(max(labels))
    _, best = _per_label_argmax(
        flat_labels[cells], flat_dist[cells].astype(np.float64), cells, max_label
    )
    return {label: int(best[label]) for label in labels if best[label] >= 0}


def backfill_threshold(
    db: Any,
    threshold_m2: int,
    label_path: Path,
    rasters: dict[str, np.ndarray],
    metadata: dict[str, Any],
    d8: np.ndarray,
    dry_run: bool,
) -> dict[str, int]:
    """Fill the four columns of the sub-catchments of one threshold.

    Returns
    -------
    dict[str, int]
        Counts: rows, heads, overland (measured), stream_heads.

    Raises
    ------
    RuntimeError
        When rows do not match the rasters (nothing is written then).
    """
    rows = db.execute(
        text(
            "SELECT id, segment_idx, max_flow_dist_m, "
            "ST_X(ST_StartPoint(longest_flow_path_geom)) AS x, "
            "ST_Y(ST_StartPoint(longest_flow_path_geom)) AS y "
            "FROM stream_catchments WHERE threshold_m2 = :threshold "
            "ORDER BY segment_idx"
        ),
        {"threshold": threshold_m2},
    ).fetchall()
    labels, label_meta = read_raster(label_path)
    if labels.shape != (metadata["nrows"], metadata["ncols"]) or (
        label_meta["transform"] != metadata["transform"]
    ):
        raise RuntimeError(f"{label_path} is not on the grid of the filled DEM")
    flat_labels = labels.ravel()
    flat_dist = rasters["flow_dist_m"].ravel()
    filled_dem = rasters["filled_dem"]
    flat_dem = filled_dem.ravel()

    heads = head_cells(rows, metadata)
    without_path = [r.segment_idx for r, h in zip(rows, heads, strict=True) if h < 0]
    farthest = farthest_cells(without_path, flat_labels, flat_dist)
    for i, row in enumerate(rows):
        if heads[i] < 0 and row.segment_idx in farthest:
            heads[i] = farthest[row.segment_idx]

    mismatched = [
        row.segment_idx
        for row, head in zip(rows, heads, strict=True)
        if head >= 0
        and (
            flat_labels[head] != row.segment_idx
            or (
                row.max_flow_dist_m is not None
                and abs(float(flat_dist[head]) - row.max_flow_dist_m)
                > FLOW_DIST_TOLERANCE_M
            )
        )
    ]
    if mismatched:
        raise RuntimeError(
            f"threshold {threshold_m2} m²: {len(mismatched)} sub-catchments do not "
            f"match the rasters (first segment_idx: {mismatched[:5]}); "
            "are these the rasters of the data in the database?"
        )

    cell_area = metadata["cellsize"] * metadata["cellsize"]
    cells = max(1, int(threshold_m2 / cell_area))
    stream_mask = (rasters["acc"] >= cells) & (filled_dem != metadata["nodata_value"])
    measured = heads >= 0
    lengths, drops = overland_segments(
        heads[measured],
        stream_mask,
        flat_dem,
        _get_transform(metadata, filled_dem.shape),
        d8=d8,
    )
    stream_heads = _stream_head_cells(
        flat_labels, stream_mask.ravel(), flat_dist, int(labels.max())
    )
    del stream_mask, labels, flat_labels

    overland = iter(zip(lengths, drops, strict=True))
    updates = []
    for row, head in zip(rows, heads, strict=True):
        length, drop = next(overland) if head >= 0 else (None, None)
        stream_head = (
            stream_heads[row.segment_idx] if row.segment_idx < stream_heads.size else -1
        )
        updates.append(
            {
                "id": row.id,
                "head": round(float(flat_dem[head]), 2) if head >= 0 else None,
                "length": length,
                "drop": drop,
                "stream": (
                    round(float(flat_dem[stream_head]), 2) if stream_head >= 0 else None
                ),
            }
        )

    counts = {
        "rows": len(rows),
        "heads": int(np.count_nonzero(measured)),
        "overland": sum(length is not None for length in lengths),
        "stream_heads": sum(u["stream"] is not None for u in updates),
    }
    if not dry_run and updates:
        db.execute(_UPDATE, updates)
        db.commit()
    return counts


def build_parser() -> Parser:
    """Return the parser of the script's command line."""
    parser = Parser(
        "backfill_flow_path_heads",
        tr(
            "Uzupełnia parametry ścieżek spływu zlewni cząstkowych z zapisanych "
            "rastrów.",
            "Fills the flow path parameters of the sub-catchments from the saved "
            "rasters.",
        ),
        examples=(
            "--input-file ../data/nmt/dem_mosaic.tif --check",
            "--input-file ../data/nmt/dem_mosaic.tif --thresholds-m2 10000",
        ),
        check=tr(
            "policz i sprawdź; niczego nie zapisuj w bazie",
            "compute and check; do not update the database",
        ),
        old_check=("--dry-run",),
    )
    parser.option(
        "--input-file",
        tr(
            "NMT przebiegu, którego rastry zapisano (liczy się nazwa, nie plik)",
            "the DEM of the run whose rasters were saved (its name counts, not the "
            "file)",
        ),
        old=("--input",),
        kind=Path,
        required=True,
    )
    parser.option(
        "--output-dir",
        tr(
            "katalog zapisanych rastrów (domyślnie katalog --input-file)",
            "directory of the saved rasters (default: that of --input-file)",
        ),
        short="-o",
        kind=Path,
        exists=True,
    )
    parser.many(
        "--thresholds-m2",
        tr(
            "progi do uzupełnienia (domyślnie wszystkie w bazie)",
            "thresholds to fill (default: every one of the database)",
        ),
        old=("--thresholds",),
        kind=int,
        unit="m2",
    )
    return parser


def _run(args: argparse.Namespace) -> Result:
    input_path = args.input_file
    directory = args.output_dir or input_path.parent
    done: dict[str, dict[str, int]] = {}
    t0 = time.time()
    with get_db_session() as db, override_statement_timeout(db, timeout_s=1800):
        present = [
            int(r[0])
            for r in db.execute(
                text("SELECT DISTINCT threshold_m2 FROM stream_catchments ORDER BY 1")
            ).fetchall()
        ]
        thresholds = args.thresholds_m2 or present
        unknown = sorted(set(thresholds) - set(present))
        label_paths = {
            t: directory / f"{input_path.stem}_10_subcatchments_{t}.tif"
            for t in thresholds
        }
        missing = [str(p) for p in label_paths.values() if not p.exists()]
        if unknown:
            raise refused(
                f"the database has no sub-catchments of {unknown} m2", "--thresholds-m2"
            )
        if missing:
            raise FileNotFoundError(f"label rasters not found: {', '.join(missing)}")

        rasters, metadata = load_hydrology_intermediates(
            input_path,
            directory,
            names=("filled_dem", "fdir", "acc", "flow_dist_m"),
        )
        d8 = d8_from_saved_flowdir(
            rasters.pop("fdir"),
            rasters["flow_dist_m"],
            rasters["filled_dem"] != metadata["nodata_value"],
        )

        for threshold_m2 in thresholds:
            counts = backfill_threshold(
                db,
                threshold_m2,
                label_paths[threshold_m2],
                rasters,
                metadata,
                d8,
                args.check,
            )
            done[str(threshold_m2)] = counts
            logger.info(
                f"threshold {threshold_m2} m²: {counts['rows']} rows, "
                f"{counts['heads']} heads, {counts['overland']} overland segments, "
                f"{counts['stream_heads']} stream heads"
                + (" (--check, nothing written)" if args.check else "")
            )

        if not args.check:
            nulls = db.execute(
                text(
                    "SELECT threshold_m2, COUNT(*) FILTER "
                    "(WHERE flow_path_head_elev_m IS NULL), COUNT(*) FILTER "
                    "(WHERE overland_length_m IS NULL), COUNT(*) FILTER "
                    "(WHERE stream_head_elev_m IS NULL) "
                    "FROM stream_catchments GROUP BY 1 ORDER BY 1"
                )
            ).fetchall()
            for t, heads, overland, streams in nulls:
                logger.info(
                    f"NULL after the backfill, threshold {t} m²: {heads} heads, "
                    f"{overland} overland segments, {streams} stream heads"
                )
    logger.info(f"Done in {time.time() - t0:.1f}s")
    rows = sum(counts["rows"] for counts in done.values())
    return Result(
        {"thresholds_m2": done},
        tr(f"Plan (--check): wierszy {rows}", f"Plan (--check): {rows} rows")
        if args.check
        else tr(f"Uzupełnione wiersze: {rows}", f"Rows filled: {rows}"),
    )


def main(argv: Sequence[str] | None = None) -> None:
    """Run the backfill."""
    run(build_parser, _run, argv, refusals=(ValueError, RuntimeError))


if __name__ == "__main__":
    main()
