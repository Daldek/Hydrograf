"""The outcome of a command a test replaces, whose document is not the command's."""

from dataclasses import dataclass

from api.envelope import Outcome


@dataclass(frozen=True)
class StandIn(Outcome):
    """An outcome that ``tests/conftest.py`` does not hold against the schema."""
