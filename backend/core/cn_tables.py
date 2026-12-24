"""
Curve numbers of the hydrologic soil-cover complexes of the land cover (ADR-097).

A hydrologic soil-cover complex is a land cover on a hydrologic soil group (HSG); its
curve number (CN) for the average antecedent runoff condition (AMC II) comes from the
tables of TR-55 (USDA-NRCS, NEH Part 630, chapter 9). Which TR-55 cover a class of
BDOT10k stands for is Hydrolog's table (``hydrolog.cover_curve_number``, formula
``cover_cn``), the one rule of the Nogat applications. This module only names the
BDOT10k class of each source of a ``land_cover`` row (``bdot_class``) and gives
Hydrolog's conversion to AMC I and III and its runoff depth of a storm.

Sources:

- USDA-SCS (1986). Urban Hydrology for Small Watersheds, TR-55, 2nd ed., tables 2-2a
  (urban areas), 2-2b (cultivated agricultural lands) and 2-2c (other agricultural
  lands).
- USDA-NRCS (2004). NEH Part 630, chapter 9 (hydrologic soil-cover complexes) and
  chapter 10 (the weighted CN of a watershed of several complexes and the weighted
  runoff, p. 10-10; the antecedent runoff condition).
"""

from collections.abc import Iterable
from typing import Final

from hydrolog import AMC, SCSCN, cover_curve_number

# The soil groups of soil_hsg, from the most to the least permeable
HSG_GROUPS: Final = ("A", "B", "C", "D")

# The BDOT10k class of each source of a land cover row: ``land_cover.bdot_class``, as
# scripts/import_landcover.py writes it, to the layer and the attribute value of
# Hydrolog's table ("none": a layer without classes, or a polygon without the
# attribute). The values that the import joins in one source have one cover there.
BDOT10K_CLASS: Final[dict[str, tuple[str, str]]] = {
    "PTGN": ("PTGN", "none"),
    "PTKM": ("PTKM", "none"),
    "PTLZ": ("PTLZ", "none"),
    "PTNZ": ("PTNZ", "none"),
    "PTNZ:przem.-skład.": ("PTNZ", "teren przemysłowo-składowy"),
    "PTNZ:urządzenia": ("PTNZ", "teren pod urządzeniami technicznymi lub budowlami"),
    "PTPL": ("PTPL", "none"),
    "PTPL:nieutwardzony": ("PTPL", "grunt naturalny"),
    "PTPL:utwardzony": ("PTPL", "masa bitumiczna"),
    "PTRK": ("PTRK", "none"),
    "PTSO": ("PTSO", "none"),
    "PTTR": ("PTTR", "none"),
    "PTTR:grunty orne": ("PTTR", "uprawa na gruntach ornych"),
    "PTTR:trawiasta": ("PTTR", "roślinność trawiasta"),
    "PTUT": ("PTUT", "none"),
    "PTWP": ("PTWP", "none"),
    "PTWZ": ("PTWZ", "none"),
    "PTZB": ("PTZB", "none"),
    "PTZB:handl.-usług.": ("PTZB", "handlowo-usługowa"),
    "PTZB:jednorodzinna": ("PTZB", "jednorodzinna"),
    "PTZB:pozostała": ("PTZB", "pozostała zabudowa"),
    "PTZB:przem.-skład.": ("PTZB", "przemysłowo-składowa"),
    "PTZB:wielorodzinna": ("PTZB", "wielorodzinna"),
    "KUKO:lotnisko": ("KUKO", "lotnisko lub lądowisko"),
    "KUPG:baza paliw": ("KUPG", "baza paliw"),
    "KUPG:el. atomowa": ("KUPG", "atomowa"),
    "KUPG:el. cieplna": ("KUPG", "cieplna"),
    "KUPG:elektrociepł.": ("KUPG", "elektrociepłownia"),
    "KUPG:gazownia": ("KUPG", "gazownia"),
    "KUPG:huta": ("KUPG", "huta"),
    "KUPG:rafineria": ("KUPG", "rafineria"),
    "KUPG:zakład metal.": ("KUPG", "zakład metalurgiczny"),
    "KUPG:zakład prod.": ("KUPG", "zakład produkcyjny, usługowy lub remontowy"),
    "KUPG:zakład utyliz.": ("KUPG", "zakład utylizacji"),
    "KUSK:kompl. sport.": ("KUSK", "kompleks sportowo-rekreacyjny"),
    "KUSK:ogród botan.": ("KUSK", "ogród botaniczny"),
    "KUSK:ogród zoolog.": ("KUSK", "ogród zoologiczny"),
    "KUSK:park": ("KUSK", "park lub skwer"),
}


def complex_cn(bdot_class: str | None, hsg: str) -> int | None:
    """CN (AMC II) of a land cover row on a soil group, from Hydrolog's table.

    Parameters
    ----------
    bdot_class : str | None
        Source of the row (``land_cover.bdot_class``).
    hsg : str
        Hydrologic soil group, "A" to "D".

    Returns
    -------
    int | None
        Curve number, 30-98; None for a source that is no class of BDOT10k
        (``BDOT10K_CLASS``): there is no cover to assume for it.

    Examples
    --------
    >>> complex_cn("PTLZ", "B")
    55
    >>> complex_cn("PTZB:handl.-usług.", "B")
    92
    """
    known = BDOT10K_CLASS.get(bdot_class or "")
    return None if known is None else cover_curve_number(hsg, *known)


def cn_for_amc(cn: float, amc: AMC) -> float:
    """CN of a watershed for an antecedent runoff condition, by Hydrolog's conversion.

    The conversion of the hydrograph (``SCSCN.adjust_cn_for_amc``: Hawkins et al.
    1985, approximating NEH 630 chapter 10, table 10-1, Hydrolog's spec
    ``scs_cn_amc``), applied to the CN of the watershed for AMC II as the hydrograph
    applies it; Hydrolog rounds the result to an integer and warns
    (``outside_applicability``) for a CN outside 55-95.

    Parameters
    ----------
    cn : float
        CN of the watershed for AMC II (1-100), e.g. the area-weighted CN.
    amc : AMC
        The antecedent runoff condition.

    Returns
    -------
    float
        CN for ``amc``: a whole number for AMC I and III.
    """
    return SCSCN(cn=cn).adjust_cn_for_amc(amc)


def runoff_mm(cn: float, precipitation_mm: float) -> float:
    """Direct runoff depth Q of a storm for AMC II, by Hydrolog's SCS-CN equation.

    ``SCSCN.effective_precipitation``: Q = (P - Ia)^2 / (P - Ia + S) for P > Ia, else
    0, with S = 25400 / CN - 254 and Ia = 0.2 S (NEH 630 chapter 10).

    Parameters
    ----------
    cn : float
        CN for AMC II (1-100), of a complex or the composite CN of a watershed.
    precipitation_mm : float
        Storm depth P [mm].

    Returns
    -------
    float
        Runoff depth Q [mm].
    """
    scs = SCSCN(cn=cn)
    return scs.effective_precipitation(precipitation_mm, AMC.II).total_effective_mm


def weighted_runoff_mm(
    complexes: Iterable[tuple[float, float]], precipitation_mm: float
) -> float:
    """Area-weighted runoff depth of soil-cover complexes, each with its own CN.

    The method of weighted Q of NEH 630 chapter 10 (p. 10-10): the runoff of each
    complex from its CN, weighted by its area, sum(A_i Q(CN_i)) / sum(A_i). It
    exceeds the runoff of the area-weighted CN (``runoff_mm`` of the composite CN)
    where the CN of the complexes differ, most for small storms; equal CN give equal
    runoff.

    Parameters
    ----------
    complexes : Iterable[tuple[float, float]]
        (CN for AMC II, area) of each complex; the area in any unit, total > 0.
    precipitation_mm : float
        Storm depth P [mm].

    Returns
    -------
    float
        Runoff depth Q [mm].
    """
    pairs = list(complexes)
    area = sum(a for _, a in pairs)
    return sum(runoff_mm(cn, precipitation_mm) * a for cn, a in pairs) / area
