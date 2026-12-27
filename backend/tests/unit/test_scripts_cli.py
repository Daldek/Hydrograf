"""The command line of every script (Nogat AGI §3, ERR-3, ERR-4).

``PROGRAM`` runs Nogat's checks of a program (``scripts/nogat_cli.py``, a copy) on
``scripts.clean`` in processes of their own. The other tests run every script in this
process, without a network and without a database.
"""

import importlib
import io
import json
import logging
import shlex
import sys
from collections.abc import Iterator
from pathlib import Path
from typing import Any

import pytest
from jsonschema import Draft202012Validator
from referencing import Registry, Resource

from core._errors import BY_CODE
from core.errors import HydrografError
from scripts import _cli, generate_interface
from scripts.nogat_cli import CHECKS, Program, problems

BACKEND = Path(__file__).resolve().parents[2]
SCHEMAS = {
    path.name: json.loads(path.read_text(encoding="utf-8"))
    for path in (BACKEND.parent / "schemas" / "nogat").glob("*.schema.json")
}
REGISTRY: Registry = Registry().with_resources(
    (schema["$id"], Resource.from_contents(schema)) for schema in SCHEMAS.values()
)
SCRIPTS = generate_interface.scripts()

PLACES = ("--output-dir", "data", "--cache-dir", "cache")
PROGRAM = Program(
    tool="hydrograf",
    argv=(sys.executable, "-m", "scripts.clean"),
    call=("--only", "rasters", *PLACES, "--check"),
    single=("--output-dir", "data"),
    write=("--only", "rasters", *PLACES, "--yes"),
    environment={"PYTHONPATH": str(BACKEND)},
    settings=False,
    waits={
        "help": "a script runs as `python -m scripts.<name>` and has no command to "
        "leave out (AGI-3.1); test_the_help_ends_with_calls_the_script_takes",
        "missing_file": "scripts.clean reads no file; "
        "test_a_missing_input_file_exits_3",
        "box": "scripts.clean takes no box; that of scripts.bootstrap is in EPSG:4326 "
        "alone (AGI-3.14)",
    },
)

# What each script needs before it says that it does not know an option
REQUIRED = {
    "analyze_watershed": "--latitude 52 --longitude 17 --precipitation-mm 40",
    "bootstrap": "--bbox 16.90,51.40,16.95,51.45",
    "delineate_dem": "--input-file x.tif --latitude 52 --longitude 17 --output-dir a",
    "download_dem": "--sheet N-34-131-C-c-2-1",
    "download_landcover": "--teryt 1465",
    "prepare_area": "--latitude 52 --longitude 17",
}


@pytest.mark.parametrize("check", CHECKS)
def test_a_script_keeps_the_convention(check: str) -> None:
    if check in PROGRAM.waits:
        pytest.skip(PROGRAM.waits[check])
    assert problems(PROGRAM, check) == []


@pytest.fixture(autouse=True)
def _alone(monkeypatch: pytest.MonkeyPatch, tmp_path: Path) -> Iterator[None]:
    """Run in an empty directory, without the settings of this machine."""
    monkeypatch.chdir(tmp_path)
    for name in ("HYDROGRAF_LANG", "NOGAT_LANG", "NOGAT_CONFIG"):
        monkeypatch.delenv(name, raising=False)
    loggers = [logging.getLogger(name) for name in ("", *_cli._LOGGERS)]
    levels = [logger.level for logger in loggers]
    yield
    for logger, level in zip(loggers, levels, strict=True):
        logger.setLevel(level)


def _main(name: str, words: str) -> int:
    """Run a script's ``main`` and return its exit code."""
    try:
        importlib.import_module(f"scripts.{name}").main(shlex.split(words))
    except SystemExit as stop:
        assert isinstance(stop.code, int)
        return stop.code
    return 0


def _valid(schema: str, document: dict[str, Any]) -> None:
    Draft202012Validator(SCHEMAS[schema], registry=REGISTRY).validate(document)


def _error(err: str) -> dict[str, Any]:
    """Return the error document, the last line of stderr."""
    document: dict[str, Any] = json.loads(err.rstrip("\n").splitlines()[-1])
    _valid("error-1.schema.json", document)
    assert document["exit_code"] == BY_CODE[document["code"]].exit_code
    return document


@pytest.mark.parametrize("name", SCRIPTS)
def test_an_error_of_each_script_is_the_document_of_the_registry(name, capsys):
    code = _main(name, f"{REQUIRED.get(name, '')} --no-such-option")

    out, err = capsys.readouterr()
    document = _error(err)
    assert (code, document["code"]) == (2, "validation_error")
    assert document["details"] == {
        "reason": "unknown_option",
        "flag": "--no-such-option",
    }
    assert document["command"] == f"scripts {name.replace('_', '-')}"
    assert "Nieznana opcja --no-such-option" in err
    assert out == ""


@pytest.mark.parametrize(
    ("name", "words"),
    [
        ("generate_dem_overlay", "--input-file no.tif --output a --meta-output b"),
        ("generate_dem_tiles", "--input-file no.tif --output-dir a --meta-output b"),
        ("generate_streams_overlay", "--input-file no.tif --output a --meta-output b"),
        ("generate_depressions", "--dem-file no.tif --filled-file no.tif"),
        ("import_landcover", "--input-file no.gpkg"),
        ("process_dem", "--input-file no.vrt"),
        ("export_catchment_parameters", "--input-file no.gpkg --key K --output a"),
        ("diagnose_catchment_exits", "--input-file no.gpkg --key K --output a"),
        (
            "check_stream_directions",
            "--input-file no.gpkg --dem-file no.vrt --geometry no.gpkg --output a",
        ),
        ("backfill_outlet_flow_dist", "--input-file no.tif"),
        ("write_instance_info", "--geometry no.gpkg"),
        ("download_dem", "--geometry no.gpkg --check"),
        ("bootstrap", "--geometry no.gpkg --check"),
    ],
)
def test_a_missing_input_file_exits_3(name, words, capsys):
    assert _main(name, words) == 3

    document = _error(capsys.readouterr().err)
    assert document["code"] == "not_found"
    assert document["details"]["reason"] == "path_missing"
    assert document["details"]["path"].startswith("no.")


@pytest.mark.parametrize(
    ("name", "missing"),
    [
        ("generate_depressions", "dem_file"),
        ("prepare_area", "latitude"),
        ("export_catchment_parameters", "input_file"),
    ],
)
def test_a_call_without_options_names_what_is_required(name, missing, capsys):
    assert _main(name, "") == 2

    details = _error(capsys.readouterr().err)["details"]
    assert (details["reason"], details["option"]) == ("missing_option", missing)


@pytest.mark.parametrize(
    ("name", "area"),
    [
        ("download_landcover", "--teryt 1465"),
        ("download_dem", "--sheet N-34-131-C-c-2-1"),
    ],
)
def test_a_longitude_alone_is_no_point(name, area, capsys):
    assert _main(name, f"{area} --longitude 21 --check") == 2

    details = _error(capsys.readouterr().err)["details"]
    assert (details["reason"], details["option"]) == ("missing_option", "latitude")


def _parser(name: str) -> _cli.Parser:
    parser = importlib.import_module(f"scripts.{name}").build_parser()
    assert isinstance(parser, _cli.Parser)
    return parser


@pytest.mark.parametrize(
    "words", ["--only rasters,hydro", "--only rasters --only hydro"]
)
def test_a_list_is_commas_or_the_option_again(words, capsys):
    _main("clean", f"{words} --output-dir data --check --json")

    envelope = json.loads(capsys.readouterr().out)
    assert [part["part"] for part in envelope["result"]["parts"]] == [
        "rasters",
        "hydro",
    ]
    assert envelope["notices"] == []


def test_a_second_word_of_a_list_is_refused(capsys):
    code = _main("clean", "--only rasters hydro --output-dir data --check")

    document = _error(capsys.readouterr().err)
    assert (code, document["details"]["value"]) == (2, "hydro")


@pytest.mark.parametrize("lang", ["pl", "en"])
@pytest.mark.parametrize("name", SCRIPTS)
def test_the_help_ends_with_calls_the_script_takes(name, lang, capsys):
    assert _main(name, f"--lang {lang} --help") == 0

    text = capsys.readouterr().out
    head = "Przykłady" if lang == "pl" else "Examples"
    examples = text.partition(head)[2].splitlines()[1:]
    assert examples
    for line in examples:
        words = shlex.split(line)
        assert words[:3] == ["python", "-m", f"scripts.{name}"]
        # No unknown option, no wrong value
        _, extra = _parser(name).parse_known_args(words[3:])
        assert extra == []


@pytest.mark.parametrize("name", SCRIPTS)
def test_every_help_text_has_both_languages(name, monkeypatch):
    monkeypatch.setattr(_cli, "_language", "pl")
    polish = _parser(name)
    monkeypatch.setattr(_cli, "_language", "en")
    english = _parser(name)

    assert polish.description != english.description
    same = [
        a.option_strings[0]
        for a, b in zip(polish._actions, english._actions, strict=True)
        if a.help == b.help
    ]
    assert same == []


def test_a_plan_of_the_data_deletes_nothing(tmp_path, capsys):
    raster = tmp_path / "data" / "nmt" / "dem_mosaic.tif"
    raster.parent.mkdir(parents=True)
    raster.write_bytes(b"0123")

    code = _main("clean", "--only rasters --output-dir data --check --json")

    envelope = json.loads(capsys.readouterr().out)
    _valid("result-1.schema.json", envelope)
    assert (code, envelope["check"], envelope["status"]) == (0, True, "ok")
    [part] = envelope["result"]["parts"]
    assert (part["files"], part["size_bytes"]) == (1, 4)
    assert raster.exists()


def test_a_clean_without_a_terminal_needs_yes(tmp_path, monkeypatch, capsys):
    raster = tmp_path / "data" / "nmt" / "dem_mosaic.tif"
    raster.parent.mkdir(parents=True)
    raster.touch()
    monkeypatch.setattr(sys, "stdin", io.StringIO("t\n"))

    refused = _main("clean", "--only rasters --output-dir data")

    document = _error(capsys.readouterr().err)
    assert (refused, document["details"]["reason"]) == (2, "confirmation_required")
    assert raster.exists()

    assert _main("clean", "--only rasters --output-dir data --yes") == 0
    assert not raster.exists()


def test_streams_that_do_not_exist_are_not_left_out(tmp_path, capsys):
    """The run went on without burning them, as if none had been asked for."""
    dem = tmp_path / "dem.tif"
    dem.touch()

    code = _main(
        "process_dem", f"--input-file {dem} --streams-file no.gpkg --no-database"
    )

    assert code == 3
    assert _error(capsys.readouterr().err)["details"]["flag"] == "--streams-file"


@pytest.mark.parametrize(
    ("error", "code", "reason"),
    [
        (FileNotFoundError("no raster"), "not_found", "path_missing"),
        (PermissionError(13, "denied", "x"), "io_error", "io_failed"),
        (ModuleNotFoundError("matplotlib"), "missing_dependency", "module_missing"),
        (ValueError("bad"), "validation_error", "invalid_input"),
        (KeyError("defect"), "internal_error", "unexpected"),
    ],
)
def test_an_exception_becomes_an_error_of_the_registry(error, code, reason):
    known = _cli.as_error(error, (ValueError,))

    assert (known.code, known.details["reason"]) == (code, reason)


def test_an_unexpected_value_error_is_no_refusal():
    assert _cli.as_error(ValueError("shape")).code == "internal_error"


def test_a_failure_of_kartograf_keeps_its_code():
    from kartograf import StoreUnavailableError

    known = _cli.as_error(
        StoreUnavailableError("no marker", hint="store init", reason="no_marker")
    )

    assert (known.code, known.details["reason"]) == ("store_unavailable", "no_marker")
    assert "store init" in known.message


def test_an_interrupted_run_exits_130(monkeypatch, capsys):
    def stop(*_: object) -> None:
        raise KeyboardInterrupt

    monkeypatch.setattr("scripts.clean.build_plan", stop)

    assert _main("clean", "--check") == 130
    assert _error(capsys.readouterr().err)["code"] == "cancelled"


def test_what_a_script_prints_never_reaches_the_document(monkeypatch, capsys):
    def noisy(*_: object) -> list[dict[str, Any]]:
        print("a print of a function")
        return []

    monkeypatch.setattr("scripts.clean.build_plan", noisy)

    _main("clean", "--check --json")

    out, err = capsys.readouterr()
    assert out.count("\n") == 1
    json.loads(out)
    assert "a print of a function" in err


def test_a_program_that_fails_says_why():
    with pytest.raises(HydrografError) as failed:
        _cli.run_program(
            [sys.executable, "-c", "import sys; sys.exit('no space')"], capture=True
        )
    assert "no space" in failed.value.message

    with pytest.raises(HydrografError) as missing:
        _cli.run_program(["no-such-program"])
    assert missing.value.code == "missing_dependency"
