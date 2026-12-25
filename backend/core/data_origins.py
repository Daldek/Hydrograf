"""
Where the data of the database come from: the table ``data_origins`` (DAT-7.1).

A loader records the files a set was made from in the transaction that writes its rows:
the provider, the key of the dataset and the version from the file's Kartograf metadata,
the SHA-256, the time and the run. A file without metadata, such as the operator's own
sewer network, has its SHA-256 alone. ``provenance list`` gives the rows.
"""

import hashlib
import logging
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from functools import cache
from pathlib import Path, PurePosixPath
from typing import Any, Final, Literal, get_args
from uuid import uuid4

from sqlalchemy import Connection, text
from sqlalchemy.orm import Session

logger = logging.getLogger(__name__)

# The sets of rows a loader replaces together: the network with its sub-catchments,
# the BDOT10k lines, the land cover, the soil groups, the depressions and the sewers
LoadedSet = Literal[
    "streams", "bdot_streams", "land_cover", "soil_hsg", "depressions", "sewers"
]
LOADED_SETS: Final[tuple[LoadedSet, ...]] = get_args(LoadedSet)

_VERSIONS: Final = "versions"

# The id of a provider by the name Kartograf writes in its place (DAT-2.3); any other
# name is its id
_PROVIDER_IDS: Final[Mapping[str, str]] = {
    "CAMELS-PL": "CAMELS",
    "Copernicus CLMS": "CLMS",
    "EMODnet": "EMODNET",
    "GUGiK": "GUGIK",
    "MaRu": "MARU",
    "PGW Wody Polskie": "PGW",
}


@dataclass(frozen=True)
class Origin:
    """One file a set was made from.

    Attributes
    ----------
    sha256 : str
        The SHA-256 of the file.
    provider : str or None
        The provider's id in capitals, ``GUGIK``.
    dataset : str or None
        The key of the dataset, ``pl.gugik.nmt_5m``.
    version : str or None
        The version in its store, a directory below the root.
    area_code : str or None
        The area of the file as its provider names it: a sheet or a county.
    """

    sha256: str
    provider: str | None = None
    dataset: str | None = None
    version: str | None = None
    area_code: str | None = None


@cache
def run_id() -> str:
    """Return the id of this run: one for everything a process loads."""
    return uuid4().hex


def _sha256(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def _store_version(path: Path, link_target: object) -> str | None:
    """Return the directory of a version below the store's root, None for no version."""
    if _VERSIONS not in path.parts and isinstance(link_target, str):
        # A standard path of the store links a version of its own segment
        path = path.parent.joinpath(link_target)
    parts: list[str] = []
    for part in path.parts:
        if part == ".." and parts:
            parts.pop()
        else:
            parts.append(part)
    if _VERSIONS not in parts:
        return None
    # <product>/<variant>/versions/<slot>/<label>_<sha8>/<file>
    start = parts.index(_VERSIONS) - 2
    return str(PurePosixPath(*parts[start:-1])) if start >= 0 else None


def file_origin(path: Path) -> Origin:
    """Return where a file comes from, by its Kartograf metadata if it has any."""
    from kartograf import InvalidSidecarError, read_sidecar

    try:
        side = read_sidecar(path)
    except InvalidSidecarError:
        return Origin(_sha256(path))
    return Origin(
        sha256=side.sha256 or _sha256(path),
        provider=_PROVIDER_IDS.get(side.provider or "", side.provider or None),
        dataset=side.dataset_key or side.dataset,
        version=_store_version(path, (side.extra or {}).get("link_target")),
        area_code=side.unit,
    )


def file_origins(paths: Iterable[Path]) -> list[Origin]:
    """Return the origins of files, each once, in the order of their paths."""
    return [file_origin(path) for path in sorted(set(paths))]


def raster_files(raster: Path) -> list[Path]:
    """Return the files a raster is made of: those of a VRT, else the raster itself."""
    if raster.suffix.lower() != ".vrt":
        return [raster]
    import rasterio

    with rasterio.open(raster) as source:
        files = [Path(name) for name in source.files]
    return [file for file in files if file != raster and file.is_file()] or [raster]


def network_origins(
    dem: Path,
    made_from: Sequence[Path],
    burned: Path | None,
    burned_from: Sequence[Path],
) -> tuple[list[Origin], list[Origin]]:
    """Return the origins of a DEM and of the lines burned into it.

    ``made_from`` and ``burned_from`` are the files of the providers the two were made
    from; without them the files of the DEM and the file of the lines count.
    """
    lines = burned_from or ([burned] if burned is not None else [])
    return file_origins(made_from or raster_files(dem)), file_origins(lines)


def record_origins(
    db: Session | Connection,
    loaded_set: LoadedSet,
    origins: Sequence[Origin],
    *,
    whole: bool,
) -> None:
    """Record the files of the rows a loader writes in this transaction.

    Parameters
    ----------
    db : Session or Connection
        The loader's session or connection; the caller commits.
    loaded_set : str
        One of ``LOADED_SETS``.
    origins : Sequence[Origin]
        The files the rows were made from.
    whole : bool
        True when the loader replaces every row of the set. Else the rows of other
        areas stay with their origins, and only those of the same dataset and area
        are replaced.
    """
    if whole:
        db.execute(
            text("DELETE FROM data_origins WHERE loaded_set = :loaded_set"),
            {"loaded_set": loaded_set},
        )
    rows = [
        {"loaded_set": loaded_set, "run_id": run_id(), **vars(origin)}
        for origin in origins
    ]
    if not rows:
        return
    if not whole:
        db.execute(
            text(
                "DELETE FROM data_origins WHERE loaded_set = :loaded_set "
                "AND sha256 IS NOT NULL "
                "AND (sha256 = :sha256 OR (dataset = :dataset "
                "AND area_code = :area_code))"
            ),
            rows,
        )
    db.execute(
        text(
            "INSERT INTO data_origins (loaded_set, provider, dataset, version, "
            "area_code, sha256, loaded_at, run_id) VALUES (:loaded_set, :provider, "
            ":dataset, :version, :area_code, :sha256, now(), :run_id)"
        ),
        rows,
    )


def copy_origins(db: Session, source: LoadedSet, target: LoadedSet) -> None:
    """Record for ``target``, made from the same rasters, the files of ``source``."""
    db.execute(
        text("DELETE FROM data_origins WHERE loaded_set = :target"),
        {"target": target},
    )
    db.execute(
        text(
            "INSERT INTO data_origins (loaded_set, provider, dataset, version, "
            "area_code, sha256, loaded_at, run_id) "
            "SELECT :target, provider, dataset, version, area_code, sha256, "
            "CASE WHEN sha256 IS NOT NULL THEN now() END, "
            "CASE WHEN sha256 IS NOT NULL THEN :run_id END "
            "FROM data_origins WHERE loaded_set = :source ORDER BY id"
        ),
        {"target": target, "source": source, "run_id": run_id()},
    )


def read_origins(db: Session) -> list[dict[str, Any]]:
    """Return the recorded files of every set, set by set in the order of loading."""
    rows = db.execute(
        text(
            "SELECT loaded_set, provider, dataset, version, area_code, sha256, "
            "loaded_at, run_id FROM data_origins ORDER BY loaded_set, id"
        )
    )
    return [dict(row) for row in rows.mappings()]
