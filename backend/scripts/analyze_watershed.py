#!/usr/bin/env python3
r"""
Kompleksowy skrypt do analizy hydrologicznej zlewni.

Workflow:
1. Pobieranie NMT z GUGiK (Kartograf)
2. Tworzenie mozaiki i przetwarzanie (pyflwdir)
3. Import do PostgreSQL
4. Wyznaczanie zlewni
5. Obliczanie parametrów morfometrycznych
6. Generowanie hydrogramu (Hydrolog) z opadu projektowego P podanego przez użytkownika
7. Wizualizacje i eksport wyników

Użycie:
    cd backend
    python -m scripts.analyze_watershed --help
    python -m scripts.analyze_watershed --latitude 52.45 --longitude 17.31 \
        --precipitation-mm 40 --check

Przykłady:
    # Analiza dla punktu: opad projektowy 40 mm w 60 min (domyślny czas trwania)
    python -m scripts.analyze_watershed --latitude 52.454937 --longitude 17.312501 \
        --precipitation-mm 40

    # Z niestandardowym CN i opadem 55 mm w 120 min
    python -m scripts.analyze_watershed --latitude 52.45 --longitude 17.31 --cn 80 \
        --precipitation-mm 55 --duration-min 120

    # Pełny pipeline z pobieraniem danych
    python -m scripts.analyze_watershed --latitude 52.45 --longitude 17.31 \
        --precipitation-mm 40 --download --process
"""

import argparse
import fnmatch
import json
import logging
import math
import sys
import textwrap
import time
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from core.attribution import (
    CATCHMENT,
    DRAINAGE,
    ProviderLines,
    instance_lines,
    is_terms,
    merge,
)
from core.constants import DEFAULT_THRESHOLD_M2
from core.errors import InvalidRequestError
from core.precipitation import record_envelope_mm
from scripts._cli import Parser, Result, run, tr
from scripts._options import add_point
from utils.kartograf_store import metadata_cache_path, store_dir

logger = logging.getLogger(__name__)

# The starts of the lines Nogat's ECO-065 dropped or renamed (H, N and the terms
# lines „Regulamin: <address>”): an older ATTRIBUTION.txt may hold them, a merge
# leaves them out
RETIRED_LINES = (
    "Dane pochodzą z serwisu hydrologicznego IMGW-PIB ",
    "Dane IMGW-PIB można wykorzystywać nieodpłatnie ",
    "Regulamin: ",
)

# A duration is a whole number of steps to this fraction of it, as Hydrolog counts
# the steps of a hyetograph (ADR-0046) and as the API checks it
WHOLE_STEPS_TOLERANCE = 1e-9


def check_storm(
    precipitation_mm: float, duration_min: int, timestep_min: float
) -> None:
    """Refuse a storm the run cannot compute.

    Hydrolog builds a hyetograph only of whole steps (ADR-0046), so the step must
    divide the storm's duration.

    Raises
    ------
    InvalidRequestError
        ``out_of_range`` for a value not above zero or a depth above the greatest
        rainfalls on earth, ``step_not_whole`` for a step that does not divide the
        duration.
    """
    for option, value in (
        ("precipitation_mm", precipitation_mm),
        ("timestep_min", timestep_min),
        ("duration_min", duration_min),
    ):
        if not math.isfinite(value) or value <= 0:
            raise InvalidRequestError(
                "cli_not_positive",
                reason="out_of_range",
                option=option,
                flag=f"--{option.replace('_', '-')}",
                value=f"{value:g}",
            )
    steps = max(round(duration_min / timestep_min), 1)
    if abs(steps * timestep_min - duration_min) > WHOLE_STEPS_TOLERANCE * duration_min:
        divisors = [d for d in range(1, duration_min + 1) if duration_min % d == 0]
        suggested = max((d for d in divisors if d <= timestep_min), default=1)
        raise InvalidRequestError(
            "storm_step_not_whole",
            reason="step_not_whole",
            option="timestep_min",
            flag="--timestep-min",
            duration_min=duration_min,
            timestep_min=float(f"{timestep_min:g}"),
            suggested=suggested,
        )
    limit_mm = record_envelope_mm(duration_min)
    if precipitation_mm > limit_mm:
        raise InvalidRequestError(
            "storm_depth_not_rain",
            reason="out_of_range",
            option="precipitation_mm",
            flag="--precipitation-mm",
            precipitation_mm=(
                int(precipitation_mm)
                if precipitation_mm.is_integer()
                else precipitation_mm
            ),
            duration_min=duration_min,
            limit_mm=round(limit_mm),
        )


# =============================================================================
# KONFIGURACJA - ZMIEŃ PARAMETRY TUTAJ
# =============================================================================


@dataclass
class AnalysisConfig:
    """Konfiguracja analizy hydrologicznej."""

    # Lokalizacja punktu zamknięcia (WGS84)
    latitude: float = 52.454937
    longitude: float = 17.312501

    # Parametry pobierania danych
    buffer_km: float = 3.0  # Bufor wokół punktu dla pobierania NMT
    scale: str = "1:10000"  # Skala mapy (1:10000, 1:25000, 1:50000)
    tiles: list[str] | None = None  # Lista godeł kafli NMT (zamiast buffer)

    # Parametry hydrologiczne
    cn: int | None = None  # CN (None = oblicz z pokrycia terenu i grup glebowych)
    teryt: str | None = None  # Kod TERYT powiatu dla BDOT10k (4 cyfry)

    # The design storm: the depth P [mm] the user gives for its duration (ADR-099);
    # a hydrograph needs it
    precipitation_mm: float | None = None
    duration_min: int = 60  # Czas trwania opadu [min]

    # Depths of the precipitation scenarios [mm]; None: the design depth x 0.6 to 1.5
    precipitation_scenarios_mm: list[float] | None = None

    # Metoda czasu koncentracji
    tc_method: str = "kirpich"  # kirpich, nrcs, giandotti

    # Parametry przetwarzania
    threshold_m2: int = DEFAULT_THRESHOLD_M2  # Próg akumulacji zlewni cząstkowych [m²]
    timestep_min: float = 5.0  # Krok czasowy hydrogramu [min]
    dem_resolution_m: float = 1.0  # Rozdzielczość DEM [m] (1.0 = oryginalna)

    # Ścieżki
    data_dir: Path = Path("../data")
    # Cache of the downloads: the Kartograf store is <cache_dir>/kartograf (ADR-061)
    cache_dir: Path = Path("../cache")
    output_dir: Path = Path("../data/results")

    # Flagi
    download_dem: bool = False  # Pobierz NMT z GUGiK
    process_dem: bool = False  # Przetwórz NMT i zaimportuj do DB
    generate_plots: bool = True  # Generuj wizualizacje
    save_json: bool = True  # Zapisz wyniki do JSON
    use_kartograf_cn: bool = True  # Używaj Kartografa do obliczania CN
    save_qgis_layers: bool = False  # Zapisz warstwy pośrednie dla QGIS
    use_cached: bool = (
        False  # Użyj cache'owanych wyników (pomiń delineację i morfometrię)
    )

    def __post_init__(self):
        """Normalise the paths and create the output directory."""
        self.data_dir = Path(self.data_dir)
        self.cache_dir = Path(self.cache_dir)
        self.output_dir = Path(self.output_dir)
        self.output_dir.mkdir(parents=True, exist_ok=True)


def data_lines(uses: frozenset[str] = CATCHMENT) -> ProviderLines:
    """Return the lines of the GUGiK and SoilGrids data of the analysed watershed.

    The watershed is delineated by the code of the API on the instance's data, the
    NMT burned with the BDOT10k watercourses, and its CN comes from the BDOT10k land
    cover and the SoilGrids soil groups (``CATCHMENT``); its boundary alone is of the
    drainage (``DRAINAGE``). The dates are those of the instance's ``instance.json``
    in FRONTEND_DATA_DIR (``core.data_sources``).
    """
    from core.config import get_settings

    return instance_lines(uses, get_settings().frontend_data_dir)


def write_attribution_file(output_dir: Path, lines: ProviderLines) -> Path | None:
    """Write the provider lines to ``ATTRIBUTION.txt`` at the root of the outputs.

    UTF-8, one line per line, the attribution lines first, then the terms lines
    (DEV-20.5). The lines of an existing file are merged in first, each line once:
    its terms lines (``is_terms``) after the attribution lines, without the lines
    ECO-065 retired (``RETIRED_LINES``). Nothing is written without lines.

    Returns
    -------
    Path | None
        The path of the file, None when nothing was written.
    """
    if not (lines.attribution or lines.terms_notice):
        return None

    path = output_dir / "ATTRIBUTION.txt"
    if path.exists():
        old = [
            x
            for x in path.read_text(encoding="utf-8").splitlines()
            if x and not x.startswith(RETIRED_LINES)
        ]
        existing = ProviderLines(
            attribution=tuple(x for x in old if not is_terms(x)),
            terms_notice=tuple(x for x in old if is_terms(x)),
        )
        lines = merge([existing, lines])

    path.write_text(
        "".join(f"{x}\n" for x in (*lines.attribution, *lines.terms_notice)),
        encoding="utf-8",
    )
    logger.info(f"Zapisano: {path}")
    return path


def draw_provider_footer(fig, lines: ProviderLines, fontsize: float = 8.0) -> None:
    """Draw the provider lines as a footer under a figure (DEV-20.5).

    The attribution lines, then the terms_notice lines, each wrapped to the figure
    width, are drawn right below the bottom edge of the figure, where
    ``savefig(bbox_inches="tight")`` extends the image to hold them. Nothing is
    drawn without lines.
    """
    text_lines = (*lines.attribution, *lines.terms_notice)
    if not text_lines:
        return

    from matplotlib.transforms import ScaledTranslation

    # A conservative average width of a DejaVu Sans character, 0.6 em, keeps the
    # wrapped lines inside the figure width
    width_chars = int(fig.get_figwidth() * 72 / (fontsize * 0.6))
    wrapped = "\n".join(
        textwrap.fill(line, width_chars, break_long_words=False, break_on_hyphens=False)
        for line in text_lines
    )
    # 10 pt below the figure, clear of the x-axis label
    offset = ScaledTranslation(0, -10 / 72, fig.dpi_scale_trans)
    fig.text(
        0.01,
        0.0,
        wrapped,
        transform=fig.transFigure + offset,
        ha="left",
        va="top",
        fontsize=fontsize,
        linespacing=1.4,
    )


# =============================================================================
# GŁÓWNE FUNKCJE
# =============================================================================


def find_existing_nmt_files(cache_dir: Path, resolution: str = "5m") -> list[Path]:
    """Find the NMT sheets of the Kartograf store of the cache for a resolution.

    Reads the store ``<cache_dir>/kartograf`` through its read API: the standard
    path of each sheet of the segments ``nmt/pl_*_<resolution>_evrf2007`` (the
    newest flight of the sheet), so it takes neither the copies of the versions
    (``versions/``) nor the links of ``full_sheet/``, other resolutions or the
    intermediate products.
    """
    from kartograf import iter_store, list_segments

    root = store_dir(cache_dir)
    files = sorted(
        entry.path
        for segment in (list_segments(root) if root.is_dir() else [])
        if fnmatch.fnmatchcase(segment, f"nmt/pl_*_{resolution}_evrf2007")
        for entry in iter_store(root, segment=segment)
        if entry.kind == "link"
    )
    if not files:
        raise FileNotFoundError(
            f"no NMT {resolution} files in {root}/nmt/pl_*_{resolution}_evrf2007/, "
            "run with --download"
        )
    return files


def download_nmt_data(config: AnalysisConfig) -> list[Path]:
    """Pobierz dane NMT z GUGiK."""
    logger.info("=" * 60)
    logger.info("KROK 1: Pobieranie NMT z GUGiK")
    logger.info("=" * 60)

    config.cache_dir.mkdir(parents=True, exist_ok=True)
    root = store_dir(config.cache_dir)
    metadata_cache = metadata_cache_path(config.cache_dir)

    # Jeśli podano konkretne kafle, użyj ich
    if config.tiles:
        from scripts.download_dem import download_sheets

        logger.info(f"Pobieranie {len(config.tiles)} kafli: {config.tiles}")
        report = download_sheets(config.tiles, root, metadata_cache)
    else:
        # Użyj bufora wokół punktu
        from scripts.download_dem import download_for_point

        report = download_for_point(
            lat=config.latitude,
            lon=config.longitude,
            buffer_km=config.buffer_km,
            root=root,
            metadata_cache_path=metadata_cache,
            scale=config.scale,
        )

    logger.info(f"Pobrano {len(report.paths)} arkuszy NMT")
    return report.paths


def process_nmt_data(config: AnalysisConfig, input_files: list[Path]) -> dict[str, Any]:
    """Przetwórz NMT i zaimportuj do bazy danych."""
    logger.info("=" * 60)
    logger.info("KROK 2: Przetwarzanie NMT")
    logger.info("=" * 60)

    from scripts.process_dem import process_dem
    from utils.raster_utils import create_vrt_mosaic, normalize_crs, resample_raster

    # Utwórz mozaikę
    mosaic_path = config.data_dir / "nmt" / "mosaic.tif"
    # Nothing else creates it: the downloads go to the store of cache_dir (ADR-061)
    mosaic_path.parent.mkdir(parents=True, exist_ok=True)
    # The store can hold sheets of PL-2000 too: one mosaic is of one system
    mosaic_path = create_vrt_mosaic(
        normalize_crs(input_files, mosaic_path.parent / "reprojected"),
        mosaic_path,
        target_crs="EPSG:2180",
    )
    logger.info(f"Utworzono mozaikę: {mosaic_path}")

    # Resample do zadanej rozdzielczości jeśli różna od 1m
    if config.dem_resolution_m > 1.0:
        resampled_path = (
            config.data_dir / "nmt" / f"mosaic_{int(config.dem_resolution_m)}m.tif"
        )
        mosaic_path = resample_raster(
            mosaic_path, resampled_path, config.dem_resolution_m, method="bilinear"
        )
        logger.info(f"Resamplowano do {config.dem_resolution_m}m: {mosaic_path}")

    # Katalog na rastery pośrednie (QGIS)
    qgis_dir = config.output_dir / "qgis" if config.save_qgis_layers else None
    if qgis_dir:
        qgis_dir.mkdir(parents=True, exist_ok=True)

    # Przetwórz i zaimportuj
    stats = process_dem(
        input_path=mosaic_path,
        clear_existing=True,
        save_intermediates=config.save_qgis_layers,
        output_dir=qgis_dir,
    )

    logger.info(
        "Inserted %d stream segments and %d sub-catchments",
        stats.get("stream_segments_inserted", 0),
        stats.get("catchments_inserted", 0),
    )
    return stats


def delineate_watershed(config: AnalysisConfig, db) -> dict[str, Any]:
    """Wyznacz zlewnię dla punktu.

    Uruchamia ten sam kod co API (``watershed delineate``, tryb
    precomputed: graf zlewni, kaskada progów, scalona granica, morfometria
    z grafu), nie ma tu drugiej implementacji.
    """
    logger.info("=" * 60)
    logger.info("KROK 3: Wyznaczanie zlewni")
    logger.info("=" * 60)

    from shapely.geometry import Polygon, shape

    from api.endpoints.watershed import delineate_watershed as delineate_endpoint
    from core.catchment_graph import (
        GRAPH_LOAD_TIMEOUT_S,
        loaded_catchment_graph,
        wait_for_catchment_graph,
    )
    from models.schemas import DelineateQuery, DelineateResponse
    from utils.geometry import (
        transform_polygon_wgs84_to_pl1992,
        transform_wgs84_to_pl1992,
    )

    logger.info(f"Punkt: ({config.latitude}, {config.longitude}) WGS84")
    logger.info(f"Próg akumulacji: {config.threshold_m2} m²")
    # The endpoint answers 503 while the catchment graph loads, and a request only
    # starts its load (E5b-01), so the script loads it first and waits for it
    if loaded_catchment_graph(db) is None:
        wait_for_catchment_graph(GRAPH_LOAD_TIMEOUT_S)

    start = time.time()
    outcome = delineate_endpoint(
        DelineateQuery(
            latitude=config.latitude,
            longitude=config.longitude,
            threshold_m2=config.threshold_m2,
        ),
        db,
    )
    delineation = outcome.document
    assert isinstance(delineation, DelineateResponse)
    notices = [str(getattr(notice, "message", "")) for notice in outcome.notices]
    for message in notices:
        logger.warning(message)
    result = delineation.watershed
    if delineation.info_message:
        logger.info(delineation.info_message)

    boundary_wgs84 = shape(result.boundary_geojson["geometry"])
    if not isinstance(boundary_wgs84, Polygon):
        raise TypeError(
            f"Granica zlewni nie jest wielokątem: {boundary_wgs84.geom_type}"
        )
    boundary = transform_polygon_wgs84_to_pl1992(boundary_wgs84)

    catchment_count = len(delineation.upstream_segment_indices or [])
    elapsed = time.time() - start
    logger.info(f"Zlewni cząstkowych: {catchment_count:,}")
    logger.info(f"Powierzchnia: {result.area_km2:.2f} km²")
    logger.info(f"Czas delineacji: {elapsed:.1f}s")

    return {
        "outlet": result.outlet.model_dump(),
        "outlet_point": transform_wgs84_to_pl1992(
            result.outlet.latitude, result.outlet.longitude
        ),
        "boundary": boundary,
        "boundary_wgs84": [list(c) for c in boundary_wgs84.exterior.coords],
        "area_km2": result.area_km2,
        "catchment_count": catchment_count,
        "morphometry": (
            result.morphometry.model_dump() if result.morphometry is not None else {}
        ),
        "hypsometric_curve": [p.model_dump() for p in result.hypsometric_curve or []],
        "main_stream_geojson": result.main_stream_geojson,
        "notices": notices,
        "elapsed_s": elapsed,
    }


def calculate_morphometry(
    config: AnalysisConfig, watershed: dict[str, Any], db
) -> dict[str, Any]:
    """Uzupełnij morfometrię zlewni o CN.

    Morfometria pochodzi z kroku 3 (te same liczby co w API); tu dochodzi CN
    wg hierarchii ``determine_cn``.
    """
    logger.info("=" * 60)
    logger.info("KROK 4: Obliczanie morfometrii")
    logger.info("=" * 60)

    from core.land_cover import determine_cn

    # Okresl CN - zunifikowana logika w determine_cn()
    cn, cn_source, cn_details = determine_cn(
        boundary=watershed["boundary"],
        db=db,
        config_cn=config.cn,
        use_kartograf=config.use_kartograf_cn,
        cache_dir=config.cache_dir,
        teryt=config.teryt,
    )

    morph = dict(watershed["morphometry"])
    if morph.get("channel_length_km") is not None:
        logger.info(f"Dlugosc cieku: {morph['channel_length_km']:.2f} km")
    if morph.get("channel_slope_m_per_m") is not None:
        logger.info(f"Spadek cieku: {morph['channel_slope_m_per_m'] * 100:.2f}%")
    if morph.get("elevation_mean_m") is not None:
        logger.info(f"Wysokosc srednia: {morph['elevation_mean_m']:.1f} m")
    logger.info(f"CN: {cn} (zrodlo: {cn_source})")

    morph["cn"] = cn
    morph["cn_source"] = cn_source
    if cn_details:
        morph["cn_details"] = cn_details

    return morph


def generate_hydrograph(
    config: AnalysisConfig,
    morph: dict[str, Any],
) -> dict[str, Any]:
    """Generate the runoff hydrograph of the design storm.

    The design storm is the depth ``config.precipitation_mm`` [mm] the user gives for
    ``config.duration_min`` (ADR-099). A storm no longer than the concentration time
    falls at once (the unit hydrograph times the effective rainfall); a longer one is
    a Beta hyetograph convolved with the unit hydrograph.

    Raises
    ------
    ValueError
        When the config holds no design depth.
    """
    P_design = config.precipitation_mm
    if P_design is None:
        raise ValueError("there is no design depth: give --precipitation-mm")
    duration_min = config.duration_min

    logger.info("=" * 60)
    logger.info("KROK 5: Generowanie hydrogramu")
    logger.info("=" * 60)

    from hydrolog import (
        SCSCN,
        BetaHyetograph,
        HydrographGenerator,
        SCSUnitHydrograph,
        WatershedParameters,
    )

    # morph niesie CN policzone w kroku 4 (determine_cn) oraz pola spoza
    # WatershedParameters (wskazniki ksztaltu i rzezby, cn_source, main_stream_coords);
    # from_dict bierze tylko pola przyjmowane przez Hydrolog.
    cn = morph["cn"]
    ws = WatershedParameters.from_dict(morph)

    # Czas koncentracji
    tc_min = ws.calculate_tc(config.tc_method)
    logger.info(f"Tc ({config.tc_method}): {tc_min:.1f} min")

    # Model SCS-CN
    area_km2 = morph["area_km2"]
    timestep = config.timestep_min

    logger.info(f"Czas trwania opadu: {duration_min} min")
    logger.info(f"Opad projektowy: {P_design:.1f} mm")

    # Dla długich opadów używamy konwolucji z hietogramem
    use_convolution = duration_min > tc_min
    if use_convolution:
        logger.info("Metoda: Konwolucja z hietogramem Beta (alpha=2, beta=5)")
    else:
        logger.info("Metoda: Opad chwilowy (duration <= tc)")

    # Unit hydrograph (do wyświetlania parametrów)
    uh = SCSUnitHydrograph(area_km2=area_km2, tc_min=tc_min)
    t_peak = uh.time_to_peak(timestep)
    q_peak_unit = uh.peak_discharge(timestep)

    logger.info(f"Czas do szczytu UH: {t_peak:.1f} min")
    logger.info(f"Przepływ jednostkowy UH: {q_peak_unit:.3f} m³/s/mm")

    # The scenarios: the config's depths, else the design depth scaled
    if config.precipitation_scenarios_mm:
        P_values = config.precipitation_scenarios_mm
    else:
        P_values = [
            P_design * 0.6,
            P_design * 0.8,
            P_design,
            P_design * 1.2,
            P_design * 1.5,
        ]

    # Inicjalizuj generator hydrogramu (z konwolucją)
    generator = HydrographGenerator(
        area_km2=area_km2,
        cn=cn,
        tc_min=tc_min,
        uh_model="scs",
    )

    # Hietogram Beta (asymetryczny - alpha=2, beta=5) z maksimum na początku
    hyetograph = BetaHyetograph(alpha=2.0, beta=5.0)

    # Oblicz scenariusze
    scenarios = []
    for P_mm in P_values:
        if use_convolution:
            # Generuj hietogram i hydrogram z konwolucją
            precip_series = hyetograph.generate(
                total_mm=P_mm,
                duration_min=duration_min,
                timestep_min=timestep,
            )
            result = generator.generate(precip_series)
            Qmax = result.peak_discharge_m3s
            Q_mm = result.total_effective_mm  # Całkowity odpływ efektywny [mm]
        else:
            # Uproszczona metoda dla krótkich opadów
            scs = SCSCN(cn=cn)
            eff_result = scs.effective_precipitation(P_mm)
            Q_mm = eff_result.total_effective_mm
            Qmax = q_peak_unit * Q_mm

        scenarios.append(
            {
                "P_mm": round(P_mm, 1),
                "Q_mm": round(Q_mm, 2),
                "Qmax_m3s": round(Qmax, 2),
            }
        )
        logger.info(f"  P={P_mm:.0f}mm -> Q={Q_mm:.1f}mm, Qmax={Qmax:.2f}m³/s")

    # Generuj pełny hydrogram dla opadu projektowego
    if use_convolution:
        precip_design = hyetograph.generate(
            total_mm=P_design,
            duration_min=duration_min,
            timestep_min=timestep,
        )
        hydro_result = generator.generate(precip_design)
        # Wyniki z zagnieżdżonego obiektu hydrograph
        hydrograph_times = hydro_result.hydrograph.times_min.tolist()
        hydrograph_q = hydro_result.hydrograph.discharge_m3s.tolist()
        Q_design = hydro_result.total_effective_mm
        Qmax_design = hydro_result.peak_discharge_m3s
        time_to_peak_hydro = hydro_result.time_to_peak_min
    else:
        # Uproszczona metoda
        uh_result = uh.generate(timestep_min=timestep)
        scs = SCSCN(cn=cn)
        runoff_result = scs.effective_precipitation(P_design)
        Q_design = runoff_result.total_effective_mm
        hydrograph_times = uh_result.times_min.tolist()
        hydrograph_q = (uh_result.ordinates_m3s * Q_design).tolist()
        Qmax_design = max(hydrograph_q)
        time_to_peak_hydro = t_peak

    logger.info(
        f"Hydrogram: Qmax={Qmax_design:.2f} m³/s, "
        f"czas do szczytu={time_to_peak_hydro:.1f} min"
    )

    return {
        "tc_method": config.tc_method,
        "tc_min": round(tc_min, 2),
        "time_to_peak_min": round(time_to_peak_hydro, 2),
        "unit_peak_m3s_mm": round(q_peak_unit, 4),
        "timestep_min": timestep,
        "cn": cn,
        "duration_min": duration_min,
        "method": "convolution" if use_convolution else "instantaneous",
        "hyetograph": "Beta(2,5)" if use_convolution else None,
        "scenarios": scenarios,
        "design_storm": {
            "P_mm": round(P_design, 1),
            "Q_mm": round(Q_design, 2),
            "Qmax_m3s": round(Qmax_design, 2),
            "time_min": [round(t, 1) for t in hydrograph_times],
            "Q_m3s": [round(q, 3) for q in hydrograph_q],
        },
    }


def save_qgis_layers(
    config: AnalysisConfig,
    watershed: dict[str, Any],
    morph: dict[str, Any],
) -> dict[str, Path]:
    """
    Zapisz warstwy pośrednie w formatach GeoPackage/GeoTIFF dla QGIS.

    Parameters
    ----------
    config : AnalysisConfig
        Konfiguracja analizy
    watershed : Dict
        Wyniki delineacji zlewni
    morph : Dict
        Parametry morfometryczne

    Returns
    -------
    Dict[str, Path]
        Słownik ścieżek do zapisanych plików
    """
    logger.info("=" * 60)
    logger.info("Zapisywanie warstw QGIS")
    logger.info("=" * 60)

    import geopandas as gpd
    from shapely.geometry import shape

    qgis_dir = config.output_dir / "qgis"
    qgis_dir.mkdir(parents=True, exist_ok=True)

    output_files = {}
    crs = "EPSG:2180"

    # 1. Granica zlewni (polygon)
    boundary_gdf = gpd.GeoDataFrame(
        {
            "area_km2": [watershed["area_km2"]],
            "catchment_count": [watershed["catchment_count"]],
        },
        geometry=[watershed["boundary"]],
        crs=crs,
    )
    path = qgis_dir / "watershed_boundary.gpkg"
    boundary_gdf.to_file(path, driver="GPKG")
    output_files["boundary"] = path
    logger.info(f"  ✅ {path.name}")

    # 2. Outlet (punkt)
    outlet = watershed["outlet"]
    outlet_gdf = gpd.GeoDataFrame(
        {"elevation": [outlet["elevation_m"]]},
        geometry=[watershed["outlet_point"]],
        crs=crs,
    )
    path = qgis_dir / "outlet.gpkg"
    outlet_gdf.to_file(path, driver="GPKG")
    output_files["outlet"] = path
    logger.info(f"  ✅ {path.name}")

    # 3. Ciek główny (linie, WGS84 z API) - jeśli API go zwróciło
    main_stream = watershed["main_stream_geojson"]
    if main_stream:
        if main_stream["type"] == "FeatureCollection":
            stream_gdf = gpd.GeoDataFrame.from_features(
                main_stream["features"], crs="EPSG:4326"
            )
        else:
            stream_gdf = gpd.GeoDataFrame(
                geometry=[shape(main_stream)], crs="EPSG:4326"
            )
        stream_gdf["length_km"] = morph["channel_length_km"]
        stream_gdf["slope_m_per_m"] = morph["channel_slope_m_per_m"]
        path = qgis_dir / "main_stream.gpkg"
        stream_gdf.to_crs(crs).to_file(path, driver="GPKG")
        output_files["main_stream"] = path
        logger.info(f"  ✅ {path.name}")

    # 4. Sieć cieków (linie) - wszystkie cieki z bazy danych
    try:
        stream_lines = extract_stream_network(qgis_dir, crs)
        if stream_lines:
            output_files["stream_network"] = stream_lines
            logger.info(f"  ✅ {stream_lines.name}")
    except Exception as e:
        logger.warning(f"Nie udało się wyeksportować sieci cieków: {e}")

    logger.info(f"Zapisano {len(output_files)} warstw do {qgis_dir}")
    return output_files


def extract_stream_network(output_dir: Path, crs: str = "EPSG:2180") -> Path | None:
    """
    Wyeksportuj sieć cieków z stream_network jako warstwę wektorową.

    Parameters
    ----------
    output_dir : Path
        Katalog wyjściowy
    crs : str
        Układ współrzędnych

    Returns
    -------
    Path or None
        Ścieżka do pliku GeoPackage lub None jeśli brak cieków
    """
    import geopandas as gpd
    from shapely import wkt
    from sqlalchemy import text

    from core.database import get_db_session

    with get_db_session() as db:
        query = text("""
            SELECT ST_AsText(geom) AS wkt,
                   strahler_order, length_m,
                   upstream_area_km2, mean_slope_percent
            FROM stream_network
            WHERE source = 'DEM_DERIVED'
            ORDER BY upstream_area_km2 DESC
        """)

        results = db.execute(query).fetchall()

    if not results:
        logger.warning("Brak segmentów ciekowych w bazie")
        return None

    segments = [
        {
            "geometry": wkt.loads(r.wkt),
            "strahler_order": r.strahler_order,
            "length_m": r.length_m,
            "upstream_area_km2": r.upstream_area_km2,
            "mean_slope_percent": r.mean_slope_percent,
        }
        for r in results
    ]

    logger.info(f"Created {len(segments):,} records")

    gdf = gpd.GeoDataFrame(segments, crs=crs)
    path = output_dir / "stream_network.gpkg"
    gdf.to_file(path, driver="GPKG")

    return path


def generate_visualizations(
    config: AnalysisConfig,
    watershed: dict[str, Any],
    morph: dict[str, Any],
    hydrograph: dict[str, Any],
) -> list[Path]:
    """Generuj wizualizacje."""
    logger.info("=" * 60)
    logger.info("KROK 6: Generowanie wizualizacji")
    logger.info("=" * 60)

    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    output_files = []
    design = hydrograph["design_storm"]
    cn = hydrograph["cn"]
    area = morph["area_km2"]

    # 1. Hydrogram
    fig1, ax1 = plt.subplots(figsize=(12, 6))
    times = design["time_min"]
    Q = design["Q_m3s"]

    ax1.fill_between(times, Q, alpha=0.3, color="blue")
    ax1.plot(times, Q, "b-", lw=2, label=f"P={design['P_mm']}mm")
    ax1.axvline(
        hydrograph["time_to_peak_min"],
        color="red",
        ls="--",
        alpha=0.7,
        label=f"Tp={hydrograph['time_to_peak_min']:.0f}min",
    )
    ax1.axhline(
        design["Qmax_m3s"],
        color="green",
        ls=":",
        alpha=0.7,
        label=f"Qmax={design['Qmax_m3s']:.2f}m³/s",
    )

    ax1.set_xlabel("Czas [min]", fontsize=11)
    ax1.set_ylabel("Przepływ Q [m³/s]", fontsize=11)
    ax1.set_title(
        f"Hydrogram SCS | A={area:.2f}km², CN={cn}, P={design['P_mm']}mm", fontsize=12
    )
    ax1.legend(fontsize=10)
    ax1.grid(True, alpha=0.3)
    ax1.set_xlim(0, max(times))
    # The design depth is the user's; the watershed and its CN are of GUGiK's and
    # ISRIC's data
    draw_provider_footer(fig1, data_lines())

    path1 = config.output_dir / "hydrograph.png"
    fig1.savefig(path1, dpi=150, bbox_inches="tight")
    output_files.append(path1)
    logger.info(f"  ✅ {path1.name}")

    # 2. Qmax vs P
    fig2, ax2 = plt.subplots(figsize=(10, 6))
    scenarios = hydrograph["scenarios"]
    P_vals = [s["P_mm"] for s in scenarios]
    Q_vals = [s["Qmax_m3s"] for s in scenarios]

    ax2.bar(
        P_vals, Q_vals, width=max(P_vals) * 0.08, color="steelblue", edgecolor="navy"
    )
    for p, q in zip(P_vals, Q_vals, strict=False):
        ax2.text(p, q + max(Q_vals) * 0.02, f"{q:.1f}", ha="center", fontsize=10)

    ax2.set_xlabel("Opad P [mm]", fontsize=11)
    ax2.set_ylabel("Qmax [m³/s]", fontsize=11)
    ax2.set_title(f"Qmax vs Opad | A={area:.2f}km², CN={cn}", fontsize=12)
    ax2.grid(True, alpha=0.3, axis="y")
    draw_provider_footer(fig2, data_lines())

    path2 = config.output_dir / "qmax_scenarios.png"
    fig2.savefig(path2, dpi=150, bbox_inches="tight")
    output_files.append(path2)
    logger.info(f"  ✅ {path2.name}")

    # 3. Profil + parametry
    fig3, (ax3a, ax3b) = plt.subplots(1, 2, figsize=(14, 5))

    curve = watershed["hypsometric_curve"]
    relief_m = morph["elevation_max_m"] - morph["elevation_min_m"]
    ax3a.plot(
        [p["relative_area"] for p in curve],
        [morph["elevation_min_m"] + p["relative_height"] * relief_m for p in curve],
        color="saddlebrown",
        lw=2,
    )
    ax3a.axhline(
        morph["elevation_mean_m"],
        color="red",
        ls="--",
        lw=2,
        label=f"Średnia: {morph['elevation_mean_m']:.1f}m",
    )
    ax3a.set_xlabel("Względna powierzchnia a/A", fontsize=11)
    ax3a.set_ylabel("Wysokość [m n.p.m.]", fontsize=11)
    ax3a.set_title("Krzywa hipsometryczna", fontsize=12)
    ax3a.legend()

    ax3b.axis("off")
    txt = f"""PARAMETRY ZLEWNI
{"─" * 32}
Powierzchnia:     {morph["area_km2"]:.2f} km²
Obwód:            {morph["perimeter_km"]:.2f} km
Długość:          {morph["length_km"]:.2f} km

Ciek główny:      {morph["channel_length_km"]:.2f} km
Spadek cieku:     {morph["channel_slope_m_per_m"] * 100:.2f} %

Wys. min:         {morph["elevation_min_m"]:.1f} m
Wys. max:         {morph["elevation_max_m"]:.1f} m
Wys. średnia:     {morph["elevation_mean_m"]:.1f} m

Średni spadek:    {morph["mean_slope_m_per_m"] * 100:.1f} %
CN:               {cn}
Tc ({hydrograph["tc_method"]}):   {hydrograph["tc_min"]:.1f} min"""

    ax3b.text(
        0.1,
        0.5,
        txt,
        transform=ax3b.transAxes,
        fontsize=12,
        va="center",
        family="monospace",
        bbox={"boxstyle": "round", "facecolor": "wheat", "alpha": 0.5},
    )
    # The hypsometric curve and the parameters, the CN with them
    draw_provider_footer(fig3, data_lines())

    path3 = config.output_dir / "watershed_profile.png"
    fig3.savefig(path3, dpi=150, bbox_inches="tight")
    output_files.append(path3)
    logger.info(f"  ✅ {path3.name}")

    # 4. Granica zlewni
    fig4, ax4 = plt.subplots(figsize=(10, 10))
    boundary = watershed["boundary"]
    x_coords = [c[0] for c in boundary.exterior.coords]
    y_coords = [c[1] for c in boundary.exterior.coords]

    ax4.fill(x_coords, y_coords, alpha=0.3, color="blue", edgecolor="navy", lw=2)

    # Where the watershed closes, the end of its stream segment: not the given point
    outlet = watershed["outlet_point"]
    ax4.plot(outlet.x, outlet.y, "ro", ms=12, label="Outlet", zorder=5)

    ax4.set_xlabel("X [m] EPSG:2180", fontsize=11)
    ax4.set_ylabel("Y [m] EPSG:2180", fontsize=11)
    ax4.set_title(f"Granica zlewni: {area:.2f} km²", fontsize=12)
    ax4.legend()
    ax4.set_aspect("equal")
    ax4.grid(True, alpha=0.3)
    draw_provider_footer(fig4, data_lines(DRAINAGE))

    path4 = config.output_dir / "watershed_boundary.png"
    fig4.savefig(path4, dpi=150, bbox_inches="tight")
    output_files.append(path4)
    logger.info(f"  ✅ {path4.name}")

    plt.close("all")

    return output_files


def save_results(
    config: AnalysisConfig,
    watershed: dict[str, Any],
    morph: dict[str, Any],
    hydrograph: dict[str, Any],
) -> Path:
    """Zapisz wyniki do JSON.

    The design storm, the user's depth and its duration, is in ``metadata.config``.
    The results carry the provider lines of the watershed's data, G and SG
    (``data_lines``), in the top-level ``attribution`` and ``terms_notice``; the
    user's depth brings no line.
    """
    logger.info("=" * 60)
    logger.info("KROK 7: Zapisywanie wyników")
    logger.info("=" * 60)

    results: dict[str, Any] = {
        "metadata": {
            "generated_at": datetime.now().isoformat(),
            "version": "0.3.0",
            "input_point": {
                "latitude": config.latitude,
                "longitude": config.longitude,
            },
            "config": {
                "threshold_m2": config.threshold_m2,
                "tc_method": config.tc_method,
                "timestep_min": config.timestep_min,
                "precipitation_mm": config.precipitation_mm,
                "duration_min": config.duration_min,
            },
        },
        "watershed": {
            "area_km2": round(watershed["area_km2"], 4),
            "outlet": watershed["outlet"],
            "notices": watershed["notices"],
            "catchment_count": watershed["catchment_count"],
            "boundary_geojson": {
                "type": "Feature",
                "properties": {"area_km2": round(watershed["area_km2"], 2)},
                "geometry": {
                    "type": "Polygon",
                    "coordinates": [watershed["boundary_wgs84"]],
                },
            },
        },
        # As measured: a slope of 0.00034 m/m rounded to 4 decimals is another slope,
        # and --use-cached computes from these values
        "morphometry": {k: v for k, v in morph.items() if k != "elapsed_s"},
        "hydrograph": hydrograph,
    }

    lines = data_lines()
    if lines.attribution:
        results["attribution"] = list(lines.attribution)
    if lines.terms_notice:
        results["terms_notice"] = list(lines.terms_notice)

    json_path = config.output_dir / "analysis_results.json"
    with open(json_path, "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)

    logger.info(f"Zapisano: {json_path}")
    return json_path


def load_cached_results(
    config: AnalysisConfig,
) -> tuple[dict[str, Any], dict[str, Any]]:
    """
    Załaduj cache'owane wyniki zlewni i morfometrii z poprzedniej analizy.

    Returns
    -------
    tuple[Dict, Dict]
        (watershed, morphometry) - dane potrzebne do ponownych obliczeń hydrologicznych
    """
    json_path = config.output_dir / "analysis_results.json"

    if not json_path.exists():
        raise FileNotFoundError(
            f"no cached results {json_path}: run the whole analysis first, without "
            "--use-cached"
        )

    logger.info(f"Ładowanie cache z: {json_path}")

    with open(json_path, encoding="utf-8") as f:
        data = json.load(f)

    # Walidacja - sprawdź czy punkt się zgadza
    cached_point = data.get("metadata", {}).get("input_point", {})
    cached_lat = cached_point.get("latitude")
    cached_lon = cached_point.get("longitude")

    if cached_lat != config.latitude or cached_lon != config.longitude:
        raise ValueError(
            f"the cached results are of the point ({cached_lat}, {cached_lon}), not "
            f"({config.latitude}, {config.longitude}): run without --use-cached"
        )

    watershed = data.get("watershed", {})
    morphometry = data.get("morphometry", {})
    if not watershed or not morphometry:
        raise ValueError("the cached results have no watershed or no morphometry")

    # Results of an earlier version name no threshold
    cached_threshold = data.get("metadata", {}).get("config", {}).get("threshold_m2")
    if cached_threshold != config.threshold_m2:
        raise ValueError(
            f"the cached results are of the threshold {cached_threshold} m2, not "
            f"{config.threshold_m2} m2: run without --use-cached"
        )

    # Odtwórz boundary_wgs84 z GeoJSON (potrzebne do save_results)
    boundary_geojson = watershed.get("boundary_geojson", {})
    if boundary_geojson:
        geometry = boundary_geojson.get("geometry", {})
        coords = geometry.get("coordinates", [[]])
        watershed["boundary_wgs84"] = coords[0] if coords else []

    # The person's CN counts here too, as in a whole analysis
    if config.cn is not None:
        morphometry.update(cn=config.cn, cn_source="config")
        morphometry.pop("cn_details", None)

    logger.info(f"  Powierzchnia: {watershed.get('area_km2', 'N/A'):.2f} km²")
    logger.info(f"  CN: {morphometry.get('cn', 'N/A')}")
    logger.info(
        f"  Długość cieku: {morphometry.get('channel_length_km', 'N/A'):.2f} km"
    )

    return watershed, morphometry


# =============================================================================
# GŁÓWNA FUNKCJA
# =============================================================================


def analyze_watershed(config: AnalysisConfig) -> dict[str, Any]:
    """
    Wykonaj pełną analizę hydrologiczną zlewni.

    Parameters
    ----------
    config : AnalysisConfig
        Konfiguracja analizy

    Returns
    -------
    dict
        Słownik z wynikami analizy
    """
    logger.info("=" * 60)
    logger.info("ANALIZA HYDROLOGICZNA ZLEWNI")
    logger.info("=" * 60)
    logger.info(f"Punkt: ({config.latitude}, {config.longitude})")
    logger.info("Design depth: %s mm", config.precipitation_mm)
    logger.info(f"Czas trwania opadu: {config.duration_min} min")
    logger.info("=" * 60)

    start_total = time.time()

    # Opcjonalnie: pobierz dane NMT
    downloaded_files = []
    if config.download_dem:
        downloaded_files = download_nmt_data(config)

    # Przetwórz NMT (jeśli --process)
    if config.process_dem:
        # Znajdź pliki NMT jeśli nie pobrano nowych
        if not downloaded_files:
            downloaded_files = find_existing_nmt_files(config.cache_dir)
            logger.info(f"Znaleziono {len(downloaded_files)} istniejących plików NMT")

        if downloaded_files:
            process_nmt_data(config, downloaded_files)
        else:
            logger.warning("Brak plików NMT do przetworzenia!")

    # Użyj cache lub oblicz od nowa
    if config.use_cached:
        # Załaduj dane z poprzedniej analizy
        logger.info("=" * 60)
        logger.info("UŻYCIE CACHE (pominięcie delineacji i morfometrii)")
        logger.info("=" * 60)
        watershed, morph = load_cached_results(config)
        db = None  # Nie potrzebujemy bazy danych
    else:
        # Połącz z bazą danych
        sys.path.insert(0, str(Path(__file__).parent.parent))
        from core.database import get_db

        db = next(get_db())

    try:
        if not config.use_cached:
            # 1. Wyznacz zlewnię
            watershed = delineate_watershed(config, db)

            # 2. Oblicz morfometrię
            morph = calculate_morphometry(config, watershed, db)

        # 3. The hydrograph of the user's design depth
        hydrograph = generate_hydrograph(config, morph)

        # 4. Zapisz warstwy QGIS (tylko przy pełnej analizie, nie z cache)
        if config.save_qgis_layers and not config.use_cached:
            save_qgis_layers(config, watershed, morph)
        elif config.save_qgis_layers and config.use_cached:
            logger.info("Pominięto zapis warstw QGIS (użyto cache, pliki już istnieją)")

        # 5. Generuj wizualizacje (tylko przy pełnej analizie)
        if config.generate_plots and not config.use_cached:
            generate_visualizations(config, watershed, morph, hydrograph)
        elif config.generate_plots and config.use_cached:
            logger.info("Pominięto wizualizacje (użyto cache)")

        # 6. Zapisz wyniki
        if config.save_json:
            save_results(config, watershed, morph, hydrograph)

        # The JSON and the plots carry the lines of the watershed's data
        if config.save_json or (config.generate_plots and not config.use_cached):
            write_attribution_file(config.output_dir, data_lines())

        elapsed_total = time.time() - start_total

        # Podsumowanie
        logger.info("=" * 60)
        logger.info("PODSUMOWANIE")
        logger.info("=" * 60)
        logger.info(f"Powierzchnia zlewni: {watershed['area_km2']:.2f} km²")
        logger.info(f"Długość cieku: {morph['channel_length_km']:.2f} km")
        logger.info(f"CN: {morph['cn']}")
        logger.info(f"Tc: {hydrograph['tc_min']:.1f} min")
        logger.info("Design depth: %.1f mm", hydrograph["design_storm"]["P_mm"])
        logger.info(f"Qmax: {hydrograph['design_storm']['Qmax_m3s']:.2f} m³/s")
        logger.info(f"Całkowity czas: {elapsed_total:.1f}s")
        # The rainfall is the user's; the watershed and its parameters come from
        # GUGiK's and ISRIC's data
        lines = data_lines()
        for line in (*lines.attribution, *lines.terms_notice):
            logger.info(line)
        logger.info("=" * 60)
        logger.info(f"Wyniki zapisane w: {config.output_dir}")

        return {
            "watershed": watershed,
            "morphometry": morph,
            "hydrograph": hydrograph,
            "elapsed_s": elapsed_total,
        }

    finally:
        if db is not None:
            db.close()


# =============================================================================
# CLI
# =============================================================================


def build_parser() -> Parser:
    """Return the parser of the script's command line."""
    point = "--latitude 52.454937 --longitude 17.312501 --precipitation-mm 40"
    parser = Parser(
        "analyze_watershed",
        tr(
            "Liczy zlewnię punktu, jej parametry i hydrogram opadu projektowego.",
            "Computes the watershed of a point, its parameters and the hydrograph of a "
            "design storm.",
        ),
        examples=(
            f"{point} --check",
            f"{point} --cn 80 --duration-min 120",
            f"{point} --download --process",
        ),
    )
    parser.section(tr("miejsce", "the place"))
    add_point(parser, required=True, buffer_km=3.0)
    parser.many(
        "--sheet",
        tr("godła arkuszy NMT zamiast --buffer-km", "NMT sheet codes, not --buffer-km"),
        old=("--tiles",),
        metavar="CODE",
    )
    parser.option(
        "--threshold-m2",
        tr(
            "próg akumulacji zlewni cząstkowych, jak w API",
            "accumulation threshold of the sub-catchments, as in the API",
        ),
        kind=int,
        default=DEFAULT_THRESHOLD_M2,
        unit="m2",
    )
    parser.section(tr("hydrologia", "the hydrology"))
    parser.option(
        "--precipitation-mm",
        tr("opad projektowy P w czasie --duration-min", "design depth P"),
        kind=float,
        required=True,
        unit="mm",
    )
    parser.option(
        "--duration-min",
        tr("czas trwania opadu", "duration of the storm"),
        old=("--duration", "-d"),
        kind=int,
        default=60,
        unit="min",
    )
    parser.option(
        "--timestep-min",
        tr("krok czasowy; dzieli --duration-min", "time step; divides --duration-min"),
        old=("--timestep",),
        kind=float,
        default=5.0,
        unit="min",
    )
    parser.option(
        "--cn",
        tr(
            "wartość CN (domyślnie z pokrycia terenu i gleb)",
            "the CN (default: from the land cover and the soils)",
        ),
        kind=int,
    )
    parser.option(
        "--teryt",
        tr(
            "4-cyfrowy kod powiatu dla BDOT10k, np. 3021",
            "4-digit code of the county for BDOT10k, 3021",
        ),
        metavar="CODE",
    )
    parser.option(
        "--tc-method",
        tr(
            "wzór na czas koncentracji: Kirpicha, NRCS albo Giandottiego",
            "formula of the time of concentration: Kirpich, NRCS or Giandotti",
        ),
        choices=("kirpich", "nrcs", "giandotti"),
        default="kirpich",
    )
    parser.switch(
        "--kartograf-cn",
        tr("weź CN z danych Kartografa (HSG)", "take the CN from Kartograf's data"),
        default=True,
    )
    parser.section(tr("dane NMT", "the NMT"))
    parser.switch(
        "--download", tr("pobierz NMT z GUGiK", "download the NMT from GUGiK")
    )
    parser.switch(
        "--process",
        tr(
            "przetwórz NMT i wczytaj go do bazy",
            "process the NMT and load it into the database",
        ),
    )
    parser.option(
        "--resolution-m",
        tr("rozdzielczość NMT; 1.0: oryginalna", "resolution of the DEM; 1.0: its own"),
        old=("--resolution",),
        kind=float,
        default=1.0,
        unit="m",
    )
    parser.section(tr("wyniki", "the results"))
    parser.option(
        "--output-dir",
        tr("katalog wyników", "directory of the results"),
        old=("--output",),
        short="-o",
        kind=Path,
        default=Path("../data/results"),
    )
    parser.switch("--plots", tr("rysuj wykresy", "draw the figures"), default=True)
    parser.switch(
        "--save-json",
        tr("zapisz wyniki jako analysis_results.json", "save analysis_results.json"),
        default=True,
        old={"--no-json": "--no-save-json"},
    )
    parser.switch(
        "--save-qgis",
        tr("zapisz warstwy dla QGIS", "save the layers for QGIS"),
    )
    parser.switch(
        "--use-cached",
        tr(
            "weź zlewnię i morfometrię z poprzednich wyników",
            "take the watershed and its parameters from the earlier results",
        ),
    )
    return parser


def _run(args: argparse.Namespace) -> Result:
    check_storm(args.precipitation_mm, args.duration_min, args.timestep_min)
    if args.check:
        steps = [
            name
            for name, wanted in (
                ("download", args.download),
                ("process", args.process),
                ("delineate", not args.use_cached),
                ("hydrograph", True),
                ("qgis", args.save_qgis and not args.use_cached),
                ("plots", args.plots and not args.use_cached),
                ("json", args.save_json),
            )
            if wanted
        ]
        listed = ", ".join(steps)
        return Result(
            {"steps": steps, "output_dir": str(args.output_dir)},
            tr(
                f"Plan (--check): kroki {listed}; wyniki w {args.output_dir}",
                f"Plan (--check): the steps {listed}; results in {args.output_dir}",
            ),
        )
    config = AnalysisConfig(
        latitude=args.latitude,
        longitude=args.longitude,
        buffer_km=args.buffer_km,
        tiles=args.sheet or None,
        threshold_m2=args.threshold_m2,
        cn=args.cn,
        teryt=args.teryt,
        precipitation_mm=args.precipitation_mm,
        duration_min=args.duration_min,
        tc_method=args.tc_method,
        timestep_min=args.timestep_min,
        dem_resolution_m=args.resolution_m,
        download_dem=args.download,
        process_dem=args.process,
        output_dir=args.output_dir,
        generate_plots=args.plots,
        save_json=args.save_json,
        use_kartograf_cn=args.kartograf_cn,
        save_qgis_layers=args.save_qgis,
        use_cached=args.use_cached,
    )
    found = analyze_watershed(config)
    area = round(found["watershed"]["area_km2"], 4)
    peak = found["hydrograph"]["design_storm"]["Qmax_m3s"]
    return Result(
        {
            "area_km2": area,
            "channel_length_km": found["morphometry"]["channel_length_km"],
            "cn": found["morphometry"]["cn"],
            "tc_min": found["hydrograph"]["tc_min"],
            "precipitation_mm": args.precipitation_mm,
            "peak_discharge_m3s": peak,
            "output_dir": str(args.output_dir),
        },
        tr(
            f"Zlewnia {area:.2f} km², Qmax {peak:.2f} m³/s; wyniki w {args.output_dir}",
            f"Watershed {area:.2f} km², peak {peak:.2f} m³/s; results in "
            f"{args.output_dir}",
        ),
    )


def main(argv: Sequence[str] | None = None) -> None:
    """Run the analysis."""
    run(build_parser, _run, argv, refusals=(ValueError,))


if __name__ == "__main__":
    main()
