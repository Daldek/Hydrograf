"""What the scripts' options declare beside argparse's own fields."""

import argparse


def declare_unit(option: argparse.Action, unit: str) -> None:
    """Name the unit of an option's value, a unit of Nogat's ``UNITS`` (CMP-4.3).

    ``scripts.nogat_interface`` writes it into ``interface/cli.json``.
    """
    option.unit = unit  # type: ignore[attr-defined]
