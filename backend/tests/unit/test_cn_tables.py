"""Unit tests of core.cn_tables: the BDOT10k class of every source of the land cover
(ADR-097) and the runoff of the soil-cover complexes (ADR-075)."""

from itertools import chain

import pytest
from hydrolog import cover_curve_number

from core.cn_tables import (
    BDOT10K_CLASS,
    HSG_GROUPS,
    complex_cn,
    runoff_mm,
    weighted_runoff_mm,
)
from scripts.import_landcover import (
    INDUSTRIAL_COMPLEX_CLASSES,
    INDUSTRIAL_POWER_PLANT_CLASSES,
    OPEN_SPACE_COMPLEX_CLASSES,
    PT_KIND_CLASSES,
    PT_LAYER_CLASSES,
)

# The layer and the attribute value of every source (bdot_class) that the import writes
IMPORTED = [
    *((cls.bdot_class, layer, "none") for layer, cls in PT_LAYER_CLASSES.items()),
    *((cls.bdot_class, layer, kind) for (layer, kind), cls in PT_KIND_CLASSES.items()),
    *(
        (cls.bdot_class, "KUPG", kind)
        for kind, cls in chain(
            INDUSTRIAL_COMPLEX_CLASSES.items(), INDUSTRIAL_POWER_PLANT_CLASSES.items()
        )
    ),
    *(
        (cls.bdot_class, layer, kind)
        for (layer, kind), cls in OPEN_SPACE_COMPLEX_CLASSES.items()
    ),
]


@pytest.mark.parametrize(("bdot_class", "layer", "value"), IMPORTED)
def test_a_source_has_the_cn_of_its_own_class_in_the_shared_table(
    bdot_class, layer, value
):
    """Also a source that joins several values, such as the paved squares."""
    assert [complex_cn(bdot_class, group) for group in HSG_GROUPS] == [
        cover_curve_number(group, layer, value) for group in HSG_GROUPS
    ]


def test_the_map_has_no_source_that_the_import_does_not_write():
    assert set(BDOT10K_CLASS) == {bdot_class for bdot_class, _, _ in IMPORTED}


@pytest.mark.parametrize("bdot_class", [None, "PTXX", "PTZB:nieznana"])
def test_a_source_that_is_no_class_has_no_cn(bdot_class):
    assert complex_cn(bdot_class, "B") is None


@pytest.mark.parametrize(
    ("bdot_class", "expected"),
    [
        # TR-55 table 2-2c: woods, good; meadow
        ("PTLZ", (30, 55, 70, 77)),
        ("PTTR:trawiasta", (30, 58, 71, 78)),
        # TR-55 table 2-2b: small grain, straight row, good
        ("PTTR:grunty orne", (63, 75, 83, 87)),
        # TR-55 table 2-2a: residential 1/3 acre and 1/8 acre, industrial, commercial
        ("PTZB:jednorodzinna", (57, 72, 81, 86)),
        ("PTZB:wielorodzinna", (77, 85, 90, 92)),
        ("KUPG:zakład prod.", (81, 88, 91, 93)),
        ("PTZB:handl.-usług.", (89, 92, 94, 95)),
        # TR-55 table 2-2a: paved; paved road with open ditches incl. right-of-way
        ("PTPL:utwardzony", (98, 98, 98, 98)),
        ("PTKM", (83, 89, 92, 93)),
        # Water surfaces (NEH 630 ch. 9, p. 9-1)
        ("PTWP", (98, 98, 98, 98)),
        # Open space, fair; dirt; newly graded areas (TR-55 table 2-2a)
        ("PTNZ:urządzenia", (49, 69, 79, 84)),
        ("PTPL:nieutwardzony", (72, 82, 87, 89)),
        ("PTWZ", (77, 86, 91, 94)),
        # Open space, good: the lawns of parks, sports grounds and airfields (ADR-078)
        ("KUSK:park", (39, 61, 74, 80)),
    ],
)
def test_cn_is_the_tr55_row_of_the_cover_of_the_source(bdot_class, expected):
    assert tuple(complex_cn(bdot_class, g) for g in HSG_GROUPS) == expected


def _scs_runoff_mm(cn, precipitation_mm):
    """Q of the SCS-CN equation, Ia = 0.2 S (NEH 630 ch. 10), in mm."""
    s = 25400 / cn - 254
    ia = 0.2 * s
    if precipitation_mm <= ia:
        return 0.0
    return (precipitation_mm - ia) ** 2 / (precipitation_mm - ia + s)


def test_complexes_of_very_different_cn_run_off_more_than_their_composite_cn():
    """Forest on A (30) and pavement (98), equal areas, P = 25 mm (NEH 630 p. 10-10).

    The composite CN 64 holds back Ia = 28.6 mm, more than the storm: no runoff; the
    pavement alone gives 19.7 mm over its half of the watershed.
    """
    complexes = [(30, 1.0), (98, 1.0)]

    weighted = weighted_runoff_mm(complexes, 25.0)
    composite = runoff_mm(64.0, 25.0)

    assert composite == 0.0
    assert weighted == pytest.approx(_scs_runoff_mm(98, 25.0) / 2)
    assert weighted == pytest.approx(9.85, abs=0.01)
    assert weighted > composite


def test_complexes_of_equal_cn_run_off_as_their_composite_cn():
    complexes = [(75, 3.0), (75, 7.0)]

    weighted = weighted_runoff_mm(complexes, 25.0)

    assert weighted == pytest.approx(runoff_mm(75.0, 25.0))
    assert weighted == pytest.approx(_scs_runoff_mm(75, 25.0))
    assert weighted == pytest.approx(0.70, abs=0.01)
