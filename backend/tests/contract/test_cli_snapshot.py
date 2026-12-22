"""Contract: ``interface/cli.json`` holds every script's command line (AGI-4.5).

Hydrograf has no command line of its own; its scripts in ``backend/scripts/`` (each a
module with ``main``, run as ``python -m scripts.<name>``) are its command lines, and
each builds its parser in ``build_parser()``, which ``scripts.generate_interface``
reads. A new script without it, or a script missing from the committed snapshot, fails
here.
"""

import importlib
import json
from argparse import ArgumentParser

import pytest

from scripts import generate_interface

SCRIPTS = generate_interface.scripts()
COMMITTED = json.loads(
    (generate_interface.DIRECTORY / "cli.json").read_text(encoding="utf-8")
)


@pytest.mark.parametrize("name", SCRIPTS)
def test_every_script_builds_its_parser_outside_main(name):
    parser = importlib.import_module(f"scripts.{name}").build_parser()

    assert isinstance(parser, ArgumentParser)


def test_cli_snapshot_holds_every_script_and_nothing_else():
    programs = [program["name"] for program in COMMITTED["programs"]]

    assert programs == [f"scripts.{name}" for name in SCRIPTS]


def test_cli_snapshot_is_the_parsers_of_the_scripts():
    with generate_interface._isolated():
        fresh = generate_interface._cli()

    assert fresh == COMMITTED
