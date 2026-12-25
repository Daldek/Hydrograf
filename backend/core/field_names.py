"""
The fields whose names change with Nogat's data model (DAT-4.1, DAT-10.2).

Hydrograf writes the present names. What it takes from others, the morphometry of a
hydrograph request, may have the old ones for good (DAT-1.2).
"""

from collections.abc import Mapping
from typing import Any, Final

# The old name and the present one of each field. The numbers
# are the same: metres per kilometre are per mille.
RENAMED: Final[Mapping[str, str]] = {
    "discharge_m3s": "discharge_m3_per_s",
    "peak_discharge_m3s": "peak_discharge_m3_per_s",
    "forest_pct": "forest_percent",
    "urban_pct": "urban_percent",
    "hsg_assumed_pct": "hsg_assumed_percent",
    "nash_forest_pct": "nash_forest_percent",
    "nash_urban_pct": "nash_urban_percent",
    "percentage": "area_percent",
    "divide_slope": "divide_slope_m_per_km",
    "relief_ratio": "relief_ratio_m_per_km",
}


def present_name(name: str) -> str:
    """Return the present name of a field given by either name."""
    return RENAMED.get(name, name)


def with_present_names(document: Any) -> Any:
    """Return an object with its fields under their present names.

    Where a document has both names of a field, the present one counts, unless it is
    null: a null hides no value.
    """
    if not isinstance(document, Mapping) or RENAMED.keys().isdisjoint(document):
        return document
    read = {
        present: document[old]
        for old, present in RENAMED.items()
        if old in document and document.get(present) is None
    }
    return {**{k: v for k, v in document.items() if k not in RENAMED}, **read}
