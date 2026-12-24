"""Generate ``interface/``, the snapshot of Hydrograf's public interfaces (AGI-4.5).

Nogat's conformance checker reads the committed snapshot at a candidate's commits
(AGI-4.7). This script reads every member from Hydrograf itself, in this process,
with Nogat's reference module ``scripts/nogat_interface.py`` (a byte-for-byte copy,
DEV-15.6):

* ``cli.json``: the command line of every script of ``backend/scripts/`` (a module
  with ``main``, run as ``python -m scripts.<name>``), read from its
  ``build_parser()`` (:func:`scripts`);
* ``catalog.json``: the catalog ``hydrograf-commands/1`` of ``api.catalog``, as
  ``GET /api/v1/commands/list`` and ``/commands/schema`` answer it;
* ``openapi.json`` and ``routes.json``: the OpenAPI document and every route of the
  FastAPI app ``api.main:app`` (``app``: the API ``/api/v1``, the tiles, the pages
  and ``/health``);
* ``config.json``: the settings of ``core.config.Settings`` at their defaults, the
  port of ``docker-compose.yml``, and the credentials with the two files each is read
  from (``core.credentials``);
* ``errors.json``: the codes of the error registry with their exit and HTTP codes.

``mcp.json``, ``library.json`` and ``calls.json`` are absent, each
with its reason (:data:`ABSENT`). While the members are read no variable of a setting
is set, ``.env`` is not read and ``NOGAT_CONFIG`` is empty, so the snapshot is the
same on every machine; the environment is restored afterwards.

Usage (in ``backend/``)::

    uv run python -m scripts.generate_interface            # write ../interface/
    uv run python -m scripts.generate_interface --check    # fail when it is stale
"""

import argparse
import contextlib
import filecmp
import importlib
import json
import os
import re
import tempfile
from collections.abc import Callable, Iterator, Sequence
from pathlib import Path
from types import ModuleType
from typing import Any

from core.errors import ConflictError
from core.version import REMOVED_IN
from scripts import nogat_interface
from scripts._cli import Parser, Result, run, tr

BACKEND = Path(__file__).resolve().parent.parent
DIRECTORY = BACKEND.parent / "interface"
COMMAND = "cd backend && uv run python -m scripts.generate_interface"
ABSENT = {
    "mcp.json": "Hydrograf has no MCP server",
    "library.json": "Hydrograf is an application, not a Python library",
    "calls.json": (
        "Hydrograf stores no calls of other tools: it computes with Hydrolog's "
        "library and reads Kartograf's files"
    ),
}
# The port of the web server in docker-compose.yml, HYDROGRAF_PORT or its default
_PORT = re.compile(r"\$\{HYDROGRAF_PORT:-(\d+)\}")


@contextlib.contextmanager
def _isolated() -> Iterator[None]:
    """Hide every setting of the environment and ``.env``, and the nogat.toml."""
    from core.config import Settings

    names = {name.upper() for name in Settings.model_fields} | {"DATABASE_URL"}
    saved = dict(os.environ)
    here = Path.cwd()
    with tempfile.TemporaryDirectory(prefix="hydrograf-interface-") as empty:
        for name in [n for n in os.environ if n.upper() in names]:
            del os.environ[name]
        os.chdir(empty)
        try:
            yield
        finally:
            os.chdir(here)
            os.environ.clear()
            os.environ.update(saved)


def scripts() -> list[str]:
    """Return the scripts of ``backend/scripts/``: the modules with a ``main``."""
    names = []
    for path in sorted((BACKEND / "scripts").glob("*.py")):
        if path.stem == "__init__":
            continue
        module = importlib.import_module(f"scripts.{path.stem}")
        if callable(getattr(module, "main", None)):
            names.append(path.stem)
    return names


def _portable(value: Any) -> Any:
    """Write a path inside the repository as ``<repository>/...``, at any depth."""
    root = str(BACKEND.parent)
    if isinstance(value, dict):
        return {key: _portable(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_portable(item) for item in value]
    if isinstance(value, str) and (value == root or value.startswith(root + os.sep)):
        return "<repository>" + value[len(root) :]
    return value


def _cli() -> dict[str, Any]:
    """Read the parser of every script, as ``python -m scripts.<name>`` runs it.

    A default inside the repository (``write_instance_info``'s directories) is
    written ``<repository>/...``, so that the snapshot is the same in every checkout.
    """
    programs = {
        f"scripts.{name}": importlib.import_module(f"scripts.{name}").build_parser()
        for name in scripts()
    }
    cli: dict[str, Any] = _portable(
        nogat_interface.read_cli(
            "hydrograf", argparse_programs=programs, removed_in=REMOVED_IN
        )
    )
    return cli


def _catalog() -> dict[str, Any]:
    """Assemble the catalog from ``commands list`` and ``commands schema``."""
    from api.catalog import command_list, command_schema

    def run(argv: list[str]) -> str:
        words = argv[1:]
        if words[:2] == ["commands", "list"]:
            return json.dumps(command_list())
        if words[:2] == ["commands", "schema"]:
            name = words[words.index("--command") + 1] if "--command" in words else None
            return json.dumps(command_schema(name))
        raise ValueError(f"no such command: {' '.join(argv)}")

    catalog: dict[str, Any] = nogat_interface.read_catalog(["hydrograf"], run=run)
    return catalog


def _config() -> dict[str, Any]:
    """Read the settings at their defaults, the credentials without values."""
    from core.config import Settings
    from core.credentials import VARIABLES, source_of

    credentials = {
        variable.lower().removeprefix("hydrograf_"): source_of(name).to_dict()
        for name, variable in VARIABLES.items()
    }
    hidden = {variable.lower() for variable in VARIABLES.values()}
    compose = (BACKEND.parent / "docker-compose.yml").read_text(encoding="utf-8")
    [port] = _PORT.findall(compose)
    keys = {
        name: {
            "value": field.get_default(call_default_factory=True),
            "source": "default",
        }
        for name, field in Settings.model_fields.items()
        if name not in hidden
    }
    keys["port"] = {"value": int(port), "source": "default"}
    document = {"keys": keys, "credentials": credentials}
    snapshot: dict[str, Any] = nogat_interface.read_config(document, "hydrograf")
    return snapshot


def _errors() -> dict[str, Any]:
    """Return the registry's codes with their exit and HTTP codes."""
    from core._errors import CODES

    return {
        "schema": "hydrograf-errors/1",
        "errors": [
            {"code": c.code, "exit_code": c.exit_code, "http_status": c.http_status}
            for c in sorted(CODES, key=lambda c: c.code)
        ],
    }


def _app() -> ModuleType:
    """Import ``api.main``, whose ``app`` is the served application."""
    import api.main

    return api.main


def snapshot() -> tuple[dict[str, Any], dict[str, str]]:
    """Read the members of ``interface/`` and the reasons of the absent ones."""
    with _isolated():
        app = _app().app
        readers: dict[str, Callable[[], Any]] = {
            "cli.json": _cli,
            "catalog.json": _catalog,
            "openapi.json": lambda: nogat_interface.read_openapi(app),
            "routes.json": lambda: nogat_interface.read_routes(
                {"app": app}, "hydrograf"
            ),
            "config.json": _config,
            "errors.json": _errors,
        }
        members = {name: read() for name, read in readers.items()}
    return members, dict(ABSENT)


def write(directory: Path) -> None:
    """Write ``interface/`` into ``directory``."""
    members, absent = snapshot()
    nogat_interface.write_interface(directory, members, absent=absent)


def stale(directory: Path = DIRECTORY) -> list[str]:
    """Return the files of ``directory`` that differ from a fresh snapshot."""
    with tempfile.TemporaryDirectory(prefix="hydrograf-interface-") as fresh:
        write(Path(fresh))
        expected = {p.name for p in Path(fresh).iterdir()}
        found = {p.name for p in directory.iterdir()} if directory.is_dir() else set()
        return sorted(
            name
            for name in expected | found
            if name not in expected
            or name not in found
            or not filecmp.cmp(Path(fresh) / name, directory / name, shallow=False)
        )


def build_parser() -> Parser:
    """Return the parser of the script's command line."""
    return Parser(
        "generate_interface",
        tr(
            "Generuje interface/, zapis publicznych interfejsów Hydrografa.",
            "Generates interface/, the snapshot of Hydrograf's public interfaces.",
        ),
        examples=("", "--check"),
        check=tr(
            "niczego nie zapisuj; błąd, gdy zapis jest nieaktualny",
            "write nothing; fail when the snapshot is stale",
        ),
    )


def _run(args: argparse.Namespace) -> Result:
    differing = [f"interface/{name}" for name in stale()]
    if differing and args.check:
        raise ConflictError("cli_copy_stale", reason="stale", files=differing)
    if differing:
        write(DIRECTORY)
    listed = ", ".join(differing)
    return Result(
        {"files": differing},
        tr(f"Zapisano: {listed}", f"Written: {listed}")
        if differing
        else tr("interface/ jest aktualny", "interface/ is up to date"),
    )


def main(argv: Sequence[str] | None = None) -> None:
    """Write ``interface/``, or with ``--check`` fail when it is stale."""
    run(build_parser, _run, argv)


if __name__ == "__main__":
    main()
