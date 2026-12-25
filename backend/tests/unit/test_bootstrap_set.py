"""Bootstrap from a set of an Archiwista project (ADR-067), with the real Kartograf.

A store written offline by Kartograf's own writers holds three NMT sheets (the two
that the area covers and one beside them, plus a second version of one of them), the
BDOT10k packages of two counties and two HSG rasters, one covering the mosaic and one
inside it, each by both rules of ``soil.hsg_depth_rule`` (ADR-079), with their
SoilGrids inputs. Each test writes an ``archiwista-project/1`` file that pins versions
of that store as Archiwista does and runs the bootstrap with ``--check``: every
check runs, nothing is processed, and a refusal ends with the error document as the
last line of standard error.
"""

import hashlib
import json
import os
import shutil
import sys
from collections.abc import Callable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import kartograf
import pytest

from core.errors import HydrografError
from scripts.bootstrap import main
from tests.kartograf_offline import (
    Counties,
    GugikIndex,
    SoilRasters,
    bdot10k_counties,
    flight,
    gugik_index,
    no_network,
    soil_rasters,
)
from tests.kartograf_offline import offline as offline  # noqa: F401
from utils.archiwista_project import Pin, pins_digest, project_area, read_project
from utils.kartograf_set import set_inputs
from utils.kartograf_store import (
    DEFAULT_HSG_DEPTH_RULE,
    HSG_DEPTH_RULES,
)

# The area overlaps these two sheets; the third lies beside them, below the first.
AREA_SHEETS = ["N-33-130-D-d-1-1", "N-33-130-D-d-1-2"]
EXTRA_SHEET = "N-33-130-D-d-1-3"
# lon/lat: from the middle of the first sheet to the middle of the second
AREA = [
    [16.890625, 52.401042],
    [16.921875, 52.401042],
    [16.921875, 52.411458],
    [16.890625, 52.411458],
    [16.890625, 52.401042],
]
COUNTIES = ["0205", "0226"]
# The boxes of the HSG rasters (EPSG:2180): around the mosaic of the three sheets,
# and inside it
HSG_BOX = (350000, 500000, 365000, 510000)
SMALL_HSG_BOX = (356000, 504000, 358000, 506000)
# The SoilGrids layers of the rules: least-permeable reads the profile, topsoil 0-5 cm
PROFILE = ("0-5cm", "5-15cm", "15-30cm", "30-60cm", "60-100cm")
TOPSOIL = ("0-5cm",)
SET = "Hydrograf 2020"
NMT = "nmt/pl_1992_5m_evrf2007/versions/"
NMT_1M = "nmt/pl_1992_1m_evrf2007"


@dataclass(frozen=True)
class Store:
    """The store of the module: its root and every version, by file stem."""

    root: Path
    versions: dict[str, list[str]]
    # The versions of the 1 m sheets, by sheet code (GUGiK's only NMT of some sheets)
    fine: dict[str, list[str]] = field(default_factory=dict)

    def version(self, stem: str, index: int = 0) -> str:
        return sorted(self.versions[stem])[index]

    def hsg(
        self, box: tuple[int, int, int, int], rule: str = DEFAULT_HSG_DEPTH_RULE
    ) -> str:
        """Return the HSG raster of ``box`` that the rule ``rule`` computed."""
        segment = HSG_DEPTH_RULES[rule].segment
        stem = "_".join(map(str, box))
        (version,) = (
            v for v in self.versions[stem] if v.startswith(f"{segment}/versions/")
        )
        return version

    def soil(
        self, box: tuple[int, int, int, int], depths: tuple[str, ...]
    ) -> list[str]:
        """Return the SoilGrids inputs of ``box`` at ``depths``."""
        stem = "_".join(map(str, box))
        return sorted(
            v
            for v in self.versions[stem]
            if v.startswith("soil/") and v.split("/")[1].rsplit("_", 2)[1] in depths
        )

    def pin(self, version: str) -> dict[str, Any]:
        """Return the pin of a version as Archiwista writes it."""
        path = self.root / version
        return {
            "producer": "kartograf",
            "version": version,
            "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
            "size_bytes": path.stat().st_size,
            "unit": path.stem,
            "label": None,
            "pinned_at": "2026-11-02T12:00:00Z",
            "pinned_by": "user",
        }


def _box(values: tuple[int, int, int, int]) -> kartograf.BBox:
    min_x, min_y, max_x, max_y = values
    return kartograf.BBox(min_x, min_y, max_x, max_y, crs="EPSG:2180")


@pytest.fixture(scope="module")
def store(tmp_path_factory: pytest.TempPathFactory) -> Store:
    """Write the store once, with Kartograf, as Archiwista's download jobs do."""
    root = tmp_path_factory.mktemp("set") / "store"
    sheets = [*AREA_SHEETS, EXTRA_SHEET]
    flights = [flight(sheet, "2020-04-18", "73715") for sheet in sheets]
    newer = flight(AREA_SHEETS[0], "2023-05-01", "84000")
    nmt = kartograf.GugikProvider(vertical_crs="EVRF2007", resolution="5m")
    fine = kartograf.GugikProvider(vertical_crs="EVRF2007", resolution="1m")
    fine_flights = [
        flight(AREA_SHEETS[1], "2021-06-01", "91000", resolution_m=1.0),
        flight(AREA_SHEETS[1], "2024-06-01", "92000", resolution_m=1.0),
    ]
    with no_network():
        with gugik_index(GugikIndex(flights)):
            kartograf.DownloadManager(nmt, root=root).download_sheets(sheets)
        # two versions of the 1 m sheet: the older flight, then the newer one
        with gugik_index(GugikIndex(fine_flights[:1])):
            kartograf.DownloadManager(fine, root=root).download_sheets(AREA_SHEETS[1:])
        with gugik_index(GugikIndex(fine_flights)):
            kartograf.DownloadManager(fine, root=root).download_sheets(
                AREA_SHEETS[1:], update="force"
            )
        with gugik_index(GugikIndex([*flights, newer])):
            kartograf.DownloadManager(nmt, root=root).download_sheets(
                AREA_SHEETS[:1], update="force"
            )
        with bdot10k_counties(Counties(COUNTIES)):
            kartograf.download_landcover(
                product="bdot10k", root=root, bbox=_box(HSG_BOX), cache=False
            )
        with soil_rasters(SoilRasters()):
            for box in (HSG_BOX, SMALL_HSG_BOX):
                for layers in HSG_DEPTH_RULES.values():
                    kartograf.calculate_hsg(
                        root=root,
                        bbox=_box(box),
                        depth=layers.depth,
                        depth_rule=layers.depth_rule,
                        cache=False,
                    )
    versions: dict[str, list[str]] = {}
    fine_versions: dict[str, list[str]] = {}
    for path in root.glob("*/*/versions/**/*"):
        if path.is_file() and not path.name.endswith(".meta.json"):
            version = path.relative_to(root).as_posix()
            by_stem = fine_versions if version.startswith(NMT_1M) else versions
            by_stem.setdefault(path.stem, []).append(version)
    return Store(root, versions, fine_versions)


class Project:
    """An Archiwista project directory of a test; its file is written on demand."""

    def __init__(self, directory: Path, store: Store) -> None:
        self.directory = directory
        self.store = store
        self.area = directory / "obszary" / "88627fe9cd5763de.geojson"
        self.area.parent.mkdir(parents=True)
        feature = {
            "type": "Feature",
            "properties": {},
            "geometry": {"type": "Polygon", "coordinates": [AREA]},
        }
        self.area.write_text(
            json.dumps({"type": "FeatureCollection", "features": [feature]})
        )
        pins = [store.version(sheet) for sheet in [*AREA_SHEETS, EXTRA_SHEET]]
        pins += [store.version(teryt) for teryt in COUNTIES]
        # the HSG raster around the mosaic of the default rule and its 15 SoilGrids
        # inputs (clay, sand and silt of the five layers of 0-100 cm)
        pins += [store.hsg(HSG_BOX), *store.soil(HSG_BOX, PROFILE)]
        self.document: dict[str, Any] = {
            "schema": "archiwista-project/1",
            "name": "Kaczawa",
            "description": "Kaczawa do Legnicy",
            "created_at": "2026-11-01T17:37:09Z",
            "created_by": "user",
            "area": {
                "path": "obszary/88627fe9cd5763de.geojson",
                "sha256": hashlib.sha256(self.area.read_bytes()).hexdigest(),
            },
            "stores": [{"producer": "kartograf", "root": str(store.root)}],
            "groups": [
                {
                    "name": SET,
                    "origin": {"kind": "local", "selections": [{"from": "file"}]},
                    "pins": [store.pin(version) for version in pins],
                }
            ],
        }

    @property
    def group(self) -> dict[str, Any]:
        group: dict[str, Any] = self.document["groups"][0]
        return group

    def close(self) -> None:
        """Close the set as Archiwista does: state, when, who and the digest."""
        self.group.update(
            state="closed",
            closed_at="2026-11-03T08:15:00Z",
            closed_by="user",
            pins_sha256=pins_digest(
                Pin(p["producer"], p["version"], p["sha256"], p["size_bytes"])
                for p in self.group["pins"]
            ),
        )

    def move_area(self, folder: str, *, layout: bool = False) -> None:
        """Move the area into ``folder`` as a migration does, marking ``layout``.

        Archiwista 0.5.1's ``project-migrate`` renames ``obszary/`` to ``areas/``,
        rewrites ``area.path`` and adds ``layout: "en"`` last (ADR-093).
        """
        target = self.directory / folder / self.area.name
        target.parent.mkdir(parents=True, exist_ok=True)
        self.area.rename(target)
        if not any(self.area.parent.iterdir()):
            self.area.parent.rmdir()
        self.area = target
        self.document["area"]["path"] = f"{folder}/{target.name}"
        if layout:
            self.document["layout"] = "en"

    def drop(self, prefix: str) -> None:
        """Remove the pins whose version starts with ``prefix``."""
        pins = self.group["pins"]
        self.group["pins"] = [p for p in pins if not p["version"].startswith(prefix)]

    def write(self) -> Path:
        (self.directory / "archiwista-project.json").write_text(
            json.dumps(self.document, ensure_ascii=False), encoding="utf-8"
        )
        return self.directory


@pytest.fixture
def project(tmp_path: Path, store: Store) -> Project:
    return Project(tmp_path / "kaczawa", store)


@dataclass
class Run:
    """The outcome of ``python -m scripts.bootstrap`` in this process."""

    code: int
    out: str
    err: str

    @property
    def document(self) -> dict[str, Any]:
        """The error document: the last line of standard error."""
        document: dict[str, Any] = json.loads(self.err.strip().splitlines()[-1])
        return document


@pytest.fixture
def bootstrap(
    tmp_path: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> Callable[..., Run]:
    """Run the bootstrap with ``--check``; PRG answers ``counties``."""

    def run(*args: str, counties: Counties | None = None) -> Run:
        monkeypatch.setattr(
            sys,
            "argv",
            [
                "bootstrap",
                *args,
                "--output-dir",
                str(tmp_path / "data"),
                "--cache-dir",
                str(tmp_path / "cache"),
                "--check",
            ],
        )
        with bdot10k_counties(counties or Counties(COUNTIES)):
            try:
                main()
                code = 0
            except SystemExit as stop:
                code = stop.code if isinstance(stop.code, int) else 1
        captured = capsys.readouterr()
        return Run(code, captured.out, captured.err)

    return run


def _snapshot(root: Path) -> dict[str, tuple[int, int]]:
    return {
        path.relative_to(root).as_posix(): (
            path.stat().st_size,
            path.stat().st_mtime_ns,
        )
        for path in root.rglob("*")
    }


@pytest.mark.usefixtures("offline")
class TestClosedSet:
    def test_a_set_without_state_gives_its_pinned_files(self, project, tmp_path):
        """A set written before sets had a state is closed; its digest is computed."""
        project.write()

        with bdot10k_counties(Counties(COUNTIES)):
            inputs = set_inputs(
                project.directory,
                SET.upper(),
                resolution="5m",
                cache_dir=tmp_path / "cache",
            )

        store = project.store
        # the pinned sheet beside the area is part of the mosaic too
        assert inputs.sheets == {
            sheet: store.root / store.version(sheet)
            for sheet in sorted([*AREA_SHEETS, EXTRA_SHEET])
        }
        assert inputs.required_sheets == tuple(AREA_SHEETS)
        assert inputs.counties == {
            teryt: store.root / store.version(teryt) for teryt in COUNTIES
        }
        assert inputs.hsg == store.root / store.hsg(HSG_BOX)
        assert len(inputs.unused) == 15  # the SoilGrids inputs of the HSG raster
        identity = inputs.identity()["set"]
        assert identity["closed_at"] is None
        assert identity["pins_sha256"] == pins_digest(inputs.pin_set.pins)
        assert identity["pins_sha256_recorded"] is False

    def test_dry_run_of_a_closed_set_in_the_shared_store(
        self, project, bootstrap, monkeypatch
    ):
        """HYDROGRAF_KARTOGRAF_ROOT names the project's store, as in staging."""
        project.close()
        monkeypatch.setenv("HYDROGRAF_KARTOGRAF_ROOT", str(project.store.root))
        before = _snapshot(project.store.root)

        run = bootstrap("--project", str(project.write()), "--set", SET)

        assert run.code == 0, run.err
        assert "nmt/pl_1992_5m_evrf2007: 3 ark. (obszar projektu: 2 ark.)" in run.out
        assert "powiaty mozaiki (PRG): 0205, 0226" in run.out
        digest = project.group["pins_sha256"]
        assert f"pins_sha256: {digest} (z pliku projektu)" in run.out
        assert _snapshot(project.store.root) == before

    def test_a_skipped_step_needs_nothing_from_the_set(self, project, bootstrap):
        project.drop("hsg/")

        run = bootstrap("--project", str(project.write()), "--set", SET, "--no-hsg")

        assert run.code == 0, run.err
        assert "raster z zestawu -" in run.out


def _fine_pin(project: Project, index: int = 1) -> str:
    """Pin a 1 m version of the second sheet of the area; return the version."""
    version = sorted(project.store.fine[AREA_SHEETS[1]])[index]
    project.group["pins"].append(project.store.pin(version))
    return version


@pytest.mark.usefixtures("offline")
class TestFinerSheets:
    """A sheet the source lacks at the run's resolution, from its 1 m (ADR-087)."""

    def test_a_sheet_missing_at_5m_comes_from_its_1m_pin(self, project, tmp_path):
        project.drop(f"{NMT}N-33/130/D/d/1/2/")
        fine = _fine_pin(project)
        project.close()

        with bdot10k_counties(Counties(COUNTIES)):
            inputs = set_inputs(
                project.write(), SET, resolution="5m", cache_dir=tmp_path / "cache"
            )

        store = project.store
        assert inputs.sheets == {
            AREA_SHEETS[0]: store.root / store.version(AREA_SHEETS[0]),
            AREA_SHEETS[1]: store.root / fine,
            EXTRA_SHEET: store.root / store.version(EXTRA_SHEET),
        }
        assert inputs.finer_sheets == {NMT_1M: (AREA_SHEETS[1],)}
        assert fine not in inputs.unused
        nmt = inputs.identity()["inputs"]["nmt"]
        assert nmt["segment"] == "nmt/pl_1992_5m_evrf2007"
        assert nmt["sheets"] == 3
        assert nmt["finer_sheets"] == {NMT_1M: [AREA_SHEETS[1]]}

    def test_the_dry_run_names_the_sheets_of_the_finer_segment(
        self, project, bootstrap
    ):
        project.drop(f"{NMT}N-33/130/D/d/1/2/")
        _fine_pin(project)
        project.close()

        run = bootstrap("--project", str(project.write()), "--set", SET)

        assert run.code == 0, run.err
        assert (
            "nmt/pl_1992_5m_evrf2007: 3 ark. (obszar projektu: 2 ark.), w tym 1 ark. "
            f"z {NMT_1M} (uśrednione do 5m)" in run.out
        )
        assert (
            f"NMT {NMT_1M} zamiast nmt/pl_1992_5m_evrf2007 (1 ark.): {AREA_SHEETS[1]}"
            in run.out
        )

    def test_a_1m_pin_of_a_sheet_the_set_has_at_5m_is_not_used(self, project, tmp_path):
        fine = _fine_pin(project)

        with bdot10k_counties(Counties(COUNTIES)):
            inputs = set_inputs(
                project.write(), SET, resolution="5m", cache_dir=tmp_path / "cache"
            )

        assert inputs.sheets[
            AREA_SHEETS[1]
        ] == project.store.root / project.store.version(AREA_SHEETS[1])
        assert inputs.finer_sheets == {}
        assert fine in inputs.unused

    def test_a_run_at_1m_takes_no_coarser_sheet(self, project, bootstrap):
        """Only a finer segment fills a gap: a 1 m run lacks the 5 m-only sheets."""
        _fine_pin(project)

        run = bootstrap(
            "--project", str(project.write()), "--set", SET, "--resolution", "1m"
        )

        assert run.code == 14
        assert run.document["details"]["reason"] == "set_sheets_missing"
        assert run.document["details"]["units"] == [AREA_SHEETS[0]]

    def test_two_versions_of_the_finer_sheet_are_refused(self, project, bootstrap):
        project.drop(f"{NMT}N-33/130/D/d/1/2/")
        _fine_pin(project, 0)
        _fine_pin(project, 1)

        run = bootstrap("--project", str(project.write()), "--set", SET)

        assert run.code == 4
        assert run.document["details"]["reason"] == "set_unit_ambiguous"
        assert run.document["details"]["units"] == [AREA_SHEETS[1]]


def _first_pin(**members: Any) -> Callable[[Project], None]:
    def change(project: Project) -> None:
        project.group["pins"][0].update(members)

    return change


def _set(**members: Any) -> Callable[[Project], None]:
    def change(project: Project) -> None:
        project.group.update(members)

    return change


def _drop(prefix: str) -> Callable[[Project], None]:
    def change(project: Project) -> None:
        project.drop(prefix)

    return change


def _schema(project: Project) -> None:
    project.document["schema"] = "archiwista-project/2"


def _area_gone(project: Project) -> None:
    project.area.unlink()


def _area_changed(project: Project) -> None:
    project.area.write_text(project.area.read_text() + "\n")


def _wrong_digest(project: Project) -> None:
    project.close()
    project.group["pins_sha256"] = "0" * 64


def _no_store(project: Project) -> None:
    project.document["stores"] = []


def _not_a_store(project: Project) -> None:
    (project.directory / "empty").mkdir()
    project.document["stores"] = [{"producer": "kartograf", "root": "empty"}]


def _second_version(project: Project) -> None:
    store = project.store
    project.group["pins"].append(store.pin(store.version(AREA_SHEETS[0], 1)))


def _small_hsg_only(project: Project) -> None:
    project.drop("hsg/")
    project.group["pins"].append(project.store.pin(project.store.hsg(SMALL_HSG_BOX)))


def _topsoil_only(project: Project) -> None:
    """The set of before ADR-079: the HSG raster of 0-5 cm and its inputs."""
    store = project.store
    project.drop("hsg/")
    project.drop("soil/")
    for version in (store.hsg(HSG_BOX, "topsoil"), *store.soil(HSG_BOX, TOPSOIL)):
        project.group["pins"].append(store.pin(version))


MISSING_VERSION = f"{NMT}N-33/130/D/d/1/1/2019-01-01_1_00000000/N-33-130-D-d-1-1.asc"
REFUSALS = {
    "a newer schema": (_schema, "unsupported", "project_schema_unsupported", 15),
    "an unknown state": (_set(state="draft"), "data_error", "project_file_invalid", 7),
    "the area file gone": (_area_gone, "not_found", "area_missing", 3),
    "the area file changed": (_area_changed, "data_error", "area_changed", 7),
    "an open set": (_set(state="open"), "conflict", "set_open", 4),
    "a digest the pins do not give": (
        _wrong_digest,
        "data_error",
        "set_digest_mismatch",
        7,
    ),
    "no Kartograf store": (_no_store, "store_unavailable", "store_missing", 8),
    "a root without a marker": (_not_a_store, "store_unavailable", "store_missing", 8),
    "a pinned file missing": (
        _first_pin(version=MISSING_VERSION),
        "not_found",
        "pin_missing",
        3,
    ),
    "a pinned file changed": (
        _first_pin(sha256="f" * 64),
        "data_error",
        "pin_changed",
        7,
    ),
    "a sheet of the area missing": (
        _drop(f"{NMT}N-33/130/D/d/1/2/"),
        "no_data",
        "set_sheets_missing",
        14,
    ),
    "two versions of a sheet": (_second_version, "conflict", "set_unit_ambiguous", 4),
    "an HSG raster inside the mosaic": (
        _small_hsg_only,
        "no_data",
        "set_hsg_missing",
        14,
    ),
    "only the HSG raster of another rule": (
        _topsoil_only,
        "no_data",
        "set_hsg_missing",
        14,
    ),
}


@pytest.mark.usefixtures("offline")
class TestRefusals:
    @pytest.mark.parametrize("case", REFUSALS)
    def test_a_refusal_ends_with_its_error_document(self, project, bootstrap, case):
        change, code, reason, exit_code = REFUSALS[case]
        change(project)

        run = bootstrap("--project", str(project.write()), "--set", SET)

        assert run.code == exit_code
        assert run.document["schema"] == "hydrograf-error/1"
        assert run.document["code"] == code
        assert run.document["details"]["reason"] == reason
        assert run.document["exit_code"] == exit_code
        assert run.document["hint"]
        assert "Błąd: " in run.err

    def test_no_project_file(self, bootstrap, tmp_path):
        run = bootstrap("--project", str(tmp_path), "--set", SET)

        assert run.code == 3
        assert run.document["details"]["reason"] == "project_file_missing"

    def test_a_fill_setting_that_is_not_true_or_false(
        self, project, bootstrap, tmp_path
    ):
        # A quoted "false" is a string, and a string is true
        config = tmp_path / "config.yaml"
        config.write_text('dem:\n  fill_enclosed_nodata: "false"\n', encoding="utf-8")

        run = bootstrap(
            "--project",
            str(project.write()),
            "--set",
            SET,
            "--config-file",
            str(config),
        )

        assert run.code == 2
        assert run.document["details"]["reason"] == "invalid_input"
        assert "dem.fill_enclosed_nodata" in run.err

    def test_a_soil_group_rule_that_is_not_known(self, project, bootstrap, tmp_path):
        config = tmp_path / "config.yaml"
        config.write_text("soil:\n  hsg_depth_rule: 0-5cm\n", encoding="utf-8")

        run = bootstrap(
            "--project",
            str(project.write()),
            "--set",
            SET,
            "--config-file",
            str(config),
        )

        assert run.code == 2
        assert run.document["details"]["reason"] == "invalid_input"
        assert "soil.hsg_depth_rule" in run.err

    def test_the_missing_sheets_are_named(self, project, bootstrap):
        project.drop(f"{NMT}N-33/130/D/d/1/2/")

        run = bootstrap("--project", str(project.write()), "--set", SET)

        assert run.document["details"]["units"] == [AREA_SHEETS[1]]

    def test_a_county_of_the_mosaic_missing_from_the_set(self, project, bootstrap):
        run = bootstrap(
            "--project",
            str(project.write()),
            "--set",
            SET,
            counties=Counties([*COUNTIES, "0261"]),
        )

        assert run.code == 14
        assert run.document["details"]["reason"] == "set_counties_missing"
        assert run.document["details"]["units"] == ["0261"]

    def test_the_county_register_not_answering(self, project, bootstrap):
        class Unavailable(Counties):
            def counties(self, bbox: Any, timeout: int = 30) -> list[str]:
                raise kartograf.DownloadError("PRG: HTTP 503")

        run = bootstrap(
            "--project",
            str(project.write()),
            "--set",
            SET,
            counties=Unavailable(COUNTIES),
        )

        assert run.code == 5
        assert run.document["details"]["reason"] == "prg_unavailable"

    def test_an_unknown_set_lists_the_sets_of_the_project(self, project, bootstrap):
        run = bootstrap("--project", str(project.write()), "--set", "2021")

        assert run.code == 3
        assert run.document["details"]["sets"] == [SET]

    def test_a_store_other_than_the_shared_one(
        self, project, bootstrap, monkeypatch, tmp_path
    ):
        (tmp_path / "other").mkdir()
        monkeypatch.setenv("HYDROGRAF_KARTOGRAF_ROOT", str(tmp_path / "other"))

        run = bootstrap("--project", str(project.write()), "--set", SET)

        assert run.code == 2
        assert run.document["details"]["reason"] == "store_mismatch"

    @pytest.mark.skipif(os.geteuid() == 0, reason="root reads any file")
    def test_an_unreadable_pinned_file(self, project, bootstrap, tmp_path):
        copy = tmp_path / "store"
        shutil.copytree(project.store.root, copy)
        project.document["stores"] = [{"producer": "kartograf", "root": str(copy)}]
        (copy / project.group["pins"][0]["version"]).chmod(0)

        run = bootstrap("--project", str(project.write()), "--set", SET)

        assert run.code == 9
        assert run.document["details"]["reason"] == "pin_unreadable"


@pytest.fixture
def host_config(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> Callable[[str], Path]:
    """Write this host's ``nogat.toml`` with ``text``, named by NOGAT_CONFIG.

    Kartograf's own variables are cleared, so the file alone gives its store root.
    """

    def write(text: str) -> Path:
        for name in ("KARTOGRAF_ROOT", "KARTOGRAF_DATA_DIR", "NOGAT_DATA_DIR"):
            monkeypatch.delenv(name, raising=False)
        path = tmp_path / "nogat.toml"
        path.write_text(text, encoding="utf-8")
        monkeypatch.setenv("NOGAT_CONFIG", str(path))
        return path

    return write


def _without_root(project: Project, **member: Any) -> None:
    """Give the project's Kartograf store no root, as Archiwista writes it (ADR-095)."""
    project.document["stores"] = [{"producer": "kartograf", **member}]


@pytest.mark.usefixtures("offline")
class TestHostStore:
    """A store without ``root`` is this host's Kartograf store (ADR-095)."""

    @pytest.mark.parametrize("member", [{}, {"root": None}], ids=["absent", "null"])
    @pytest.mark.parametrize("table", ["[kartograf] root", "[nogat] data_dir"])
    def test_a_store_without_root_is_the_one_nogat_toml_names(
        self, project, bootstrap, host_config, tmp_path, member, table
    ):
        if table == "[kartograf] root":
            root = project.store.root
            host_config(f"[kartograf]\nroot = '{root}'\n")
        else:
            data_dir = tmp_path / "nogat"
            root = data_dir / "kartograf"
            shutil.copytree(project.store.root, root)
            host_config(f"[nogat]\ndata_dir = '{data_dir}'\n")
        _without_root(project, **member)

        run = bootstrap("--project", str(project.write()), "--set", SET)

        assert run.code == 0, run.err
        assert f"Magazyn:     {root}\n" in run.out

    def test_hydrograf_kartograf_root_comes_before_nogat_toml(
        self, project, bootstrap, host_config, monkeypatch, tmp_path
    ):
        host_config(f"[nogat]\ndata_dir = '{tmp_path / 'elsewhere'}'\n")
        monkeypatch.setenv("HYDROGRAF_KARTOGRAF_ROOT", str(project.store.root))
        _without_root(project)

        run = bootstrap("--project", str(project.write()), "--set", SET)

        assert run.code == 0, run.err
        assert f"Magazyn:     {project.store.root}\n" in run.out

    @pytest.mark.parametrize("relative", [False, True], ids=["absolute", "relative"])
    def test_a_root_of_the_file_is_read_as_written(
        self, project, bootstrap, host_config, tmp_path, relative
    ):
        """nogat.toml names another store; the project's own root still counts."""
        host_config(f"[nogat]\ndata_dir = '{tmp_path / 'elsewhere'}'\n")
        store = project.store.root
        written = os.path.relpath(store, project.directory) if relative else str(store)
        project.document["stores"] = [{"producer": "kartograf", "root": written}]

        run = bootstrap("--project", str(project.write()), "--set", SET)

        assert run.code == 0, run.err
        assert f"Magazyn:     {project.directory / written}\n" in run.out

    def test_a_store_without_root_missing_on_this_host(
        self, project, bootstrap, host_config, tmp_path
    ):
        data_dir = tmp_path / "nogat"
        host_config(f"[nogat]\ndata_dir = '{data_dir}'\n")
        _without_root(project)

        run = bootstrap("--project", str(project.write()), "--set", SET)

        assert run.code == 8
        assert run.document["code"] == "store_unavailable"
        details = run.document["details"]
        assert details["reason"] == "store_missing"
        assert details["root"] == str(data_dir / "kartograf")
        assert details["setting"] == "<data_dir>/kartograf"
        assert run.document["hint"]

    @pytest.mark.skipif(os.geteuid() == 0, reason="root searches any directory")
    def test_a_store_of_this_host_that_cannot_be_searched(
        self, project, bootstrap, host_config, tmp_path
    ):
        """A root Kartograf cannot look into, as on a share that is down: exit 8."""
        locked = tmp_path / "locked"
        root = locked / "kartograf"
        root.mkdir(parents=True)
        host_config(f"[kartograf]\nroot = '{root}'\n")
        _without_root(project)
        locked.chmod(0)
        try:
            run = bootstrap("--project", str(project.write()), "--set", SET)
        finally:
            locked.chmod(0o700)

        assert run.code == 8
        details = run.document["details"]
        assert details["reason"] == "store_missing"
        assert details["root"] == str(root)
        # Python 3.12 raises EACCES from the marker's lookup, so the setting is the
        # list of every one; from 3.14 ``Path.is_file`` answers False and Kartograf
        # names the table. Either way the setting names the table that gave the root.
        assert "[kartograf] root" in details["setting"]


@pytest.mark.usefixtures("offline")
class TestSoilGroupRule:
    """``soil.hsg_depth_rule`` names the HSG raster that a set gives (ADR-079)."""

    @pytest.mark.parametrize("rule", [None, "least-permeable", "topsoil"])
    def test_the_raster_of_the_rule_is_taken_from_a_set_with_both(
        self, project, bootstrap, tmp_path, rule
    ):
        store = project.store
        project.group["pins"].append(store.pin(store.hsg(HSG_BOX, "topsoil")))
        config = tmp_path / "config.yaml"  # empty: the defaults
        config.write_text(
            f"soil:\n  hsg_depth_rule: {rule}\n" if rule is not None else "",
            encoding="utf-8",
        )

        run = bootstrap(
            "--project",
            str(project.write()),
            "--set",
            SET,
            "--config-file",
            str(config),
        )

        assert run.code == 0, run.err
        raster = store.hsg(HSG_BOX, rule or "least-permeable")
        assert f"Dane glebowe HSG: raster z zestawu {raster}," in run.out

    def test_a_set_without_the_raster_of_the_rule_names_the_command_that_makes_it(
        self, project, bootstrap, tmp_path
    ):
        """No fallback to the raster of 0-5 cm: the refusal's command fixes the set."""
        root = tmp_path / "store"
        shutil.copytree(project.store.root, root)
        project.document["stores"] = [{"producer": "kartograf", "root": str(root)}]
        _topsoil_only(project)

        refused = bootstrap("--project", str(project.write()), "--set", SET)

        segment = "hsg/global_soilgrids_0-100cm_least-permeable_mean"
        details = refused.document["details"]
        assert (refused.code, details["reason"]) == (14, "set_hsg_missing")
        assert (details["segment"], details["depth_rule"]) == (
            segment,
            "least-permeable",
        )
        assert segment in refused.document["message"]
        command = details["command"]
        assert command in refused.document["hint"]
        assert command in refused.err  # the Polish hint for a person
        options = command.split()
        assert options[:5] == [
            "kartograf",
            "soil",
            "hsg",
            "--depth-rule",
            "least-permeable",
        ]
        assert options[5] == "--bbox"

        # The command's box through Kartograf into the project's store, then pinned:
        # the raster the run takes
        corners = [float(value) for value in options[6].split(",")]
        with soil_rasters(SoilRasters()):
            report = kartograf.calculate_hsg(
                root=root,
                bbox=kartograf.BBox(*corners, crs="EPSG:2180"),
                depth_rule="least-permeable",
                cache=False,
            )
        version = report.files[0].file.version_path.relative_to(root).as_posix()
        project.group["pins"].append(Store(root, {}).pin(version))

        run = bootstrap("--project", str(project.write()), "--set", SET)

        assert run.code == 0, run.err
        assert version.startswith(f"{segment}/versions/")
        assert f"Dane glebowe HSG: raster z zestawu {version}," in run.out


@pytest.mark.usefixtures("offline")
class TestAreaOptionsAgainstASharedStore:
    @pytest.mark.parametrize(
        "area",
        [
            ["--bbox", "16.89,52.40,16.92,52.41"],
            ["--sheet", AREA_SHEETS[0]],
            ["--geometry", "obszar.gpkg"],
        ],
    )
    def test_an_area_option_is_refused_before_anything_is_written(
        self, bootstrap, monkeypatch, tmp_path, area
    ):
        shared = tmp_path / "shared"
        shared.mkdir()
        monkeypatch.setenv("HYDROGRAF_KARTOGRAF_ROOT", str(shared))

        run = bootstrap(*area)

        assert run.code == 12
        assert run.document["code"] == "forbidden"
        assert run.document["details"]["reason"] == "shared_store_read_only"
        assert list(shared.iterdir()) == []
        assert not (tmp_path / "cache").exists()

    def test_a_project_without_a_set_is_an_invalid_call(self, bootstrap, tmp_path):
        run = bootstrap("--project", str(tmp_path))

        assert run.code == 2
        assert run.document["code"] == "validation_error"
        assert run.document["details"]["reason"] == "missing_option"


def test_the_digest_is_the_one_archiwista_writes_on_close():
    """The test vector that Archiwista's draft sets use too."""
    pins = [
        Pin("kartograf", "nmt/pl_1992_5m_evrf2007/versions/b.asc", "b" * 64, 1),
        Pin("kartograf", "hsg/a.tif", "a" * 64, 1),
    ]

    assert pins_digest(pins) == (
        "e7319a8d77a126fc2eb12f46b92ef5ac98a5b2132808474eebbb222fd5c691fe"
    )


class TestAreaFolders:
    """``areas/`` of Archiwista 0.5.1 and ``obszary/`` both read within /1 (ADR-093)."""

    @pytest.mark.parametrize(
        ("folder", "layout"),
        [("obszary", False), ("obszary", True), ("areas", False), ("areas", True)],
    )
    def test_the_area_is_read_under_either_folder(self, project, folder, layout):
        if folder != "obszary" or layout:
            project.move_area(folder, layout=layout)

        read = read_project(project.write())

        assert read.area is not None
        assert read.area.path == f"{folder}/{project.area.name}"
        assert project_area(read) == project.area

    @pytest.mark.parametrize("folder", ["eksport", "Areas", "areas2", "dane/areas"])
    def test_an_area_under_another_folder_is_invalid(self, project, folder):
        project.move_area(folder, layout=True)

        with pytest.raises(HydrografError) as raised:
            read_project(project.write())

        assert raised.value.code == "data_error"
        assert raised.value.details["reason"] == "project_file_invalid"
        assert raised.value.details["pointer"] == "/area/path"
        assert raised.value.details["rule"] == "area_path"

    def test_a_migrated_project_stays_unsupported_as_schema_2(self, project):
        project.move_area("areas", layout=True)
        _schema(project)

        with pytest.raises(HydrografError) as raised:
            read_project(project.write())

        assert raised.value.code == "unsupported"
        assert raised.value.details["reason"] == "project_schema_unsupported"

    @pytest.mark.usefixtures("offline")
    def test_the_bootstrap_reads_a_migrated_copy_of_a_project(
        self, project, bootstrap, tmp_path, monkeypatch
    ):
        project.close()
        project.write()
        copy = Project(tmp_path / "migrated" / "kaczawa", project.store)
        copy.document = json.loads(json.dumps(project.document))
        copy.move_area("areas", layout=True)
        monkeypatch.setenv("HYDROGRAF_KARTOGRAF_ROOT", str(project.store.root))

        original = bootstrap("--project", str(project.directory), "--set", SET)
        migrated = bootstrap("--project", str(copy.write()), "--set", SET)

        assert not (copy.directory / "obszary").exists()
        assert original.code == migrated.code == 0, migrated.err
        # the same plan, the area read from its new folder
        assert migrated.out == original.out.replace(
            str(project.area), str(copy.area)
        ).replace(str(project.directory), str(copy.directory))
        assert f"{copy.directory}/areas/{copy.area.name}" in migrated.out
