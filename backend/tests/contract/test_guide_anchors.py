"""
The guide's anchors (Nogat DEV-2.6, ECO-101; ADR-093).

Hydrograf 0.8.1 gave the guide's Polish anchors English ids (Nogat's plan
2026-12-02-english-identifiers, Appendix C). Every anchor of a released guide still
opens its part: it is an id of the page, or a former id that `js/guide.js` maps to an
id of the page; an alias is never an id itself, so it cannot shadow one. Every link
into the guide, its own `href="#…"` and `aria-labelledby` and the app's (i) (the
`guide` of `js/info-texts.js`), names an id of the page, never a former one.
tests/e2e/test_guide.py opens every alias in the browser.
"""

import re
from pathlib import Path

FRONTEND = Path(__file__).resolve().parents[3] / "frontend"
GUIDE = FRONTEND / "guide" / "index.html"

# Every id of the guide of Hydrograf 0.8.0 (frontend/instrukcja/index.html at v0.8.0)
# fmt: off
RELEASED = frozenset((
    "theme-auto", "theme-light", "theme-dark", "tresc", "start", "spis",
    "toc-title", "terms-link", "na-start", "na-start-title", "czym-jest",
    "czego-oczekiwac", "zastosowania", "pytania", "kto", "jak-zaczac", "trzy-kroki",
    "slowniczek", "zanim-zaczniesz", "ekran", "tryby", "warstwy", "podklady",
    "linie-splywu", "sfincs", "mzp", "wyznaczanie", "wynik", "parametry", "rzezba",
    "objasnienia", "hietogram", "wlasna-seria", "krok-opad", "hydrogram",
    "krok-amc", "zaawansowany", "przekazanie", "siec", "siec-wynik", "krok-sfincs",
    "hydrogram-sfincs", "profil", "telefon", "uwagi", "problemy",
    "objasnienia-wielkosci", "objasnienia-wielkosci-title", "o-parametry",
    "o-area_km2", "o-perimeter_km", "o-length_km", "o-elevation_min_m",
    "o-elevation_max_m", "o-elevation_mean_m", "o-mean_slope_m_per_m",
    "o-channel_length_km", "o-real_channel_length_km", "o-channel_slope_m_per_m",
    "o-flow_path_length_km", "o-flow_path_slope_m_per_m",
    "o-flow_path_equal_area_slope_m_per_m", "o-overland_length_km",
    "o-overland_slope_m_per_m", "o-divide_flow_path_km", "o-cn", "o-ksztalt",
    "o-compactness_coefficient", "o-circularity_ratio", "o-elongation_ratio",
    "o-form_factor", "o-lemniscate_ratio", "o-rzezba", "o-relief_ratio",
    "o-divide_slope", "o-hypsometric_integral", "o-siec-rzeczna",
    "o-drainage_density_km_per_km2", "o-stream_frequency_per_km2",
    "o-max_strahler_order", "o-bdot_coverage", "o-siec-zlewni",
    "o-network-headwater", "o-network-intermediate", "o-reach_length_km",
    "o-reach_slope_m_per_m", "o-reach_vector_length_km", "o-opad",
    "o-hydro-duration", "o-hydro-arf", "o-hydro-hietogram-type", "o-hydro-alpha",
    "o-hydro-amc", "o-custom-rain", "o-pmaxtp_interpolation", "o-rain-export",
    "o-total_effective_mm", "o-initial_abstraction_mm", "o-hydrogram",
    "o-hydro-uh-model", "o-hydro-tc-method", "o-hydro-tc-runoff-coeff",
    "o-hydro-tc-retardance", "o-hydro-nash-estimation", "o-hydro-snyder-ct",
    "o-hydro-snyder-cp", "o-nash_urban_pct", "o-nash_urban_fraction", "o-modele-hj",
    "o-hydro-uh-model-scs", "o-hydro-uh-model-nash", "o-hydro-uh-model-snyder",
    "o-nash", "o-hydro-nash-estimation-from_lutz",
    "o-hydro-nash-estimation-from_urban_regression", "o-metody-tc",
    "o-hydro-tc-method-nrcs", "o-hydro-tc-method-kirpich",
    "o-hydro-tc-method-giandotti", "o-hydro-tc-method-faa",
    "o-hydro-tc-method-kerby", "o-hydro-tc-method-kerby_kirpich",
))
# fmt: on

_ALIAS = re.compile(r"\s*'([a-z0-9_-]+)': '([a-z0-9_-]+)',")


def _ids() -> set[str]:
    return set(re.findall(r'\bid="([^"]+)"', GUIDE.read_text(encoding="utf-8")))


def guide_aliases() -> dict[str, str]:
    """The table of js/guide.js, former anchor -> id: one alias a line."""
    text = (FRONTEND / "js" / "guide.js").read_text(encoding="utf-8")
    block = re.search(r"var ALIASES = \{\n(.*?)\n\s*\};", text, re.DOTALL)
    assert block, "js/guide.js has no table ALIASES"
    aliases: dict[str, str] = {}
    for line in block[1].splitlines():
        entry = _ALIAS.fullmatch(line)
        assert entry, f"not an alias: {line!r}"
        assert entry[1] not in aliases, f"two aliases of {entry[1]}"
        aliases[entry[1]] = entry[2]
    return aliases


def test_an_alias_names_an_id_of_the_page_and_is_no_id_itself():
    ids, aliases = _ids(), guide_aliases()

    assert {
        alias: target for alias, target in aliases.items() if target not in ids
    } == {}
    assert sorted(set(aliases) & ids) == []


def test_every_id_of_a_released_guide_still_opens_its_part():
    assert sorted(RELEASED - _ids() - set(guide_aliases())) == []


def test_every_link_into_the_guide_names_an_id_of_the_page():
    page = GUIDE.read_text(encoding="utf-8")
    info_texts = (FRONTEND / "js" / "info-texts.js").read_text(encoding="utf-8")
    links = {
        "href": re.findall(r'href="#([^"]+)"', page),
        "aria-labelledby": re.findall(r'aria-labelledby="([^"]+)"', page),
        "info-texts guide": re.findall(r"^\s*guide: '([^']+)',$", info_texts, re.M),
    }

    assert all(links.values())
    ids = _ids()
    assert {kind: sorted(set(found) - ids) for kind, found in links.items()} == {
        kind: [] for kind in links
    }
