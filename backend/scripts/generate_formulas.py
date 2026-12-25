"""Generate ``docs/FORMULAS.md`` from the specs of the conventions (Nogat CMP-2.6).

The specs are ``TIER_B`` and ``DELEGATED`` of ``scripts/formula_specs.py``;
``tests/unit/test_cmp.py`` compares the file with this output.

Usage
-----
    cd backend
    uv run python -m scripts.generate_formulas           # write docs/FORMULAS.md
    uv run python -m scripts.generate_formulas --check   # fail when it is stale
"""

import argparse
from collections.abc import Sequence
from pathlib import Path

from core.errors import ConflictError
from scripts._cli import Parser, Result, run, tr
from scripts.formula_specs import DELEGATED, TIER_B
from scripts.nogat_formulas import formulas_markdown

ROOT = Path(__file__).resolve().parents[2]
DOCUMENT = ROOT / "docs" / "FORMULAS.md"


def document() -> str:
    """Return the text of ``docs/FORMULAS.md``."""
    return formulas_markdown(
        (), TIER_B, delegated=DELEGATED, title="Formulas of Hydrograf"
    )


def build_parser() -> Parser:
    """Return the parser of the script's command line."""
    return Parser(
        "generate_formulas",
        tr(
            "Generuje docs/FORMULAS.md z deklaracji scripts/formula_specs.py.",
            "Generates docs/FORMULAS.md from the declarations of "
            "scripts/formula_specs.py.",
        ),
        examples=("", "--check"),
        check=tr(
            "niczego nie zapisuj; błąd, gdy dokument jest nieaktualny",
            "write nothing; fail when the document is stale",
        ),
    )


def _run(args: argparse.Namespace) -> Result:
    text = document()
    name = DOCUMENT.relative_to(ROOT).as_posix()
    stale = not DOCUMENT.is_file() or DOCUMENT.read_text(encoding="utf-8") != text
    if stale and args.check:
        raise ConflictError("cli_copy_stale", reason="stale", files=[name])
    if stale:
        DOCUMENT.write_text(text, encoding="utf-8", newline="\n")
    return Result(
        {"files": [name] if stale else []},
        tr(f"Zapisano: {name}", f"Written: {name}")
        if stale
        else tr(f"{name} jest aktualny", f"{name} is up to date"),
    )


def main(argv: Sequence[str] | None = None) -> None:
    """Write the document, or with ``--check`` fail when it is stale."""
    run(build_parser, _run, argv)


if __name__ == "__main__":
    main()
