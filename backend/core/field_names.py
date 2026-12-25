"""
The fields whose names change with Nogat's data model (DAT-4.1, DAT-10.2).

A reader learns a new name before any writer uses it (DAT-1.1): what Hydrograf takes
from others, the morphometry of a hydrograph request, may have either name. It still
writes the old ones.
"""

from collections.abc import Mapping
from typing import Any, Final

# The old name, which Hydrograf writes, and the present one of each field. The numbers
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
_WRITTEN: Final = {new: old for old, new in RENAMED.items()}


def written_name(name: str) -> str:
    """Return the name under which Hydrograf writes a field given by either name."""
    return _WRITTEN.get(name, name)


def with_written_names(document: Any) -> Any:
    """Return an object with its fields under the names Hydrograf writes.

    Where a document has both names of a field, the present one counts, unless it is
    null: a null hides no value.
    """
    if not isinstance(document, Mapping) or _WRITTEN.keys().isdisjoint(document):
        return document
    renamed = {
        old: document[name]
        for name, old in _WRITTEN.items()
        if name in document and (document[name] is not None or old not in document)
    }
    return {
        **{name: value for name, value in document.items() if name not in _WRITTEN},
        **renamed,
    }
