"""
Pydantic models of the options and the domain documents of the commands (ADR-091).

The options of each command of ``api.catalog`` are one model here (the query of a GET
route, the body of a POST route), and its result is the model of its domain document,
which the envelope ``hydrograf-result/1`` carries as ``result``.
"""

import math
from typing import Annotated, Any, Literal

from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    StringConstraints,
    ValidationInfo,
    field_validator,
    model_validator,
)

from core.constants import DEFAULT_THRESHOLD_M2
from core.field_names import present_name, with_present_names
from core.precipitation import MAX_DURATION_MIN, record_depth_error

# The providers' lines of a response with GUGiK or SoilGrids data (core/attribution.py)
DATA_ATTRIBUTION = (
    "The lines the terms of its data's providers require on every product made with "
    "it, verbatim, to show with it and to carry on (Nogat DEV §20, ADR-083): G for "
    "the GUGiK products used (NMT, BDOT10k) with the years their data were created "
    "and the days they were downloaded, and SG for SoilGrids (the soil groups)"
)
# The system of the heights beside it (Nogat DAT-5.2, core/height_systems.py)
VERTICAL_CRS = (
    "The system of the heights: `EPSG:9651`, PL-EVRF2007-NH, for the NMT of GUGiK; "
    "null when the instance does not name it"
)
DATA_TERMS_NOTICE = (
    "The links to the terms of the same providers (Nogat DEV-20.7), shown right after "
    "`attribution`; empty: G and SG need none"
)


class NoOptions(BaseModel):
    """The options of a command that takes none."""


class DelineateRequest(BaseModel):
    """Request for watershed delineation.

    When threshold_m2 is provided, uses pre-computed catchments (fast).
    When omitted, performs precise on-the-fly delineation.
    """

    latitude: float = Field(
        ...,
        ge=-90,
        le=90,
        description="Latitude in WGS84 (decimal degrees)",
        examples=[52.23],
    )
    longitude: float = Field(
        ...,
        ge=-180,
        le=180,
        description="Longitude in WGS84 (decimal degrees)",
        examples=[21.01],
    )
    threshold_m2: int | None = Field(
        None,
        gt=0,
        description=(
            "Flow accumulation threshold [m2]. If provided, uses pre-computed "
            "catchments (fast). If omitted, performs precise on-the-fly delineation."
        ),
        examples=[10000],
    )


class DelineateQuery(DelineateRequest):
    """The options of ``watershed delineate``, in the query of its GET route."""

    include_hypsometric_curve: bool = Field(
        False,
        description="Add the hypsometric curve in the precise mode (without "
        "threshold_m2); the precomputed mode always adds it",
    )


class OutletInfo(BaseModel):
    """
    Information about watershed outlet point.

    Attributes
    ----------
    latitude : float
        Outlet latitude in WGS84
    longitude : float
        Outlet longitude in WGS84
    elevation_m : float
        Outlet elevation in meters above sea level
    vertical_crs : str, optional
        System of the elevation
    """

    latitude: float = Field(..., description="Outlet latitude in WGS84")
    longitude: float = Field(..., description="Outlet longitude in WGS84")
    elevation_m: float = Field(..., description="Outlet elevation [m a.s.l.]")
    vertical_crs: str | None = Field(None, description=VERTICAL_CRS)


class MorphometricParameters(BaseModel):
    """
    Morphometric parameters compatible with Hydrolog's WatershedParameters.

    This schema matches the Hydrolog library's WatershedParameters dataclass,
    enabling seamless integration between Hydrograf (GIS) and Hydrolog (hydrology).

    Attributes
    ----------
    area_km2 : float
        Watershed area [km2]
    perimeter_km : float
        Watershed perimeter [km]
    length_km : float
        Watershed length (max distance from outlet) [km]
    elevation_min_m : float
        Minimum elevation at outlet [m a.s.l.]
    elevation_max_m : float
        Maximum elevation in watershed [m a.s.l.]
    elevation_mean_m : float, optional
        Area-weighted mean elevation [m a.s.l.]
    mean_slope_m_per_m : float, optional
        Area-weighted mean slope [m/m]
    channel_length_km : float, optional
        Main channel length along the DEM stream network, from the outlet to the
        channel head at the accumulation threshold [km]
    channel_slope_m_per_m : float, optional
        Main channel slope from its source (the channel head) to the outlet [m/m]
    real_channel_length_km : float, optional
        Length of the main channel along BDOT10k streams, from the outlet [km]
    flow_path_length_km : float, optional
        Longest flow path from the hydraulically most distant point of the
        watershed (usually on the divide, possibly on an internal ridge) to the
        outlet [km]
    flow_path_slope_m_per_m : float, optional
        (Elevation of its head − outlet elevation) / its length [m/m]
    flow_path_equal_area_slope_m_per_m : float, optional
        Equal-area slope of the longitudinal profile of the longest flow path,
        S = 2A/L² (Lutz's Jg) [m/m]
    overland_length_km, overland_slope_m_per_m : float, optional
        Length [km] and slope [m/m] of the overland segment of the longest flow
        path, from its head to the DEM stream network of the delineation threshold
    cn : float, optional
        SCS Curve Number (0-100); area-weighted values carry one decimal
    forest_percent, urban_percent : float, optional
        Shares of forest and of urbanised land [%] in the land cover, Lutz's W and U
    source : str, optional
        Data source identifier
    crs : str, optional
        Coordinate reference system
    vertical_crs : str, optional
        System of the heights
    """

    area_km2: float = Field(..., ge=0, description="Watershed area [km2]")
    perimeter_km: float = Field(..., ge=0, description="Watershed perimeter [km]")
    length_km: float = Field(..., ge=0, description="Watershed length [km]")
    elevation_min_m: float = Field(..., description="Minimum elevation [m a.s.l.]")
    elevation_max_m: float = Field(..., description="Maximum elevation [m a.s.l.]")
    elevation_mean_m: float | None = Field(
        None, description="Area-weighted mean elevation [m a.s.l.]"
    )
    mean_slope_m_per_m: float | None = Field(
        None, ge=0, description="Area-weighted mean slope [m/m]"
    )
    channel_length_km: float | None = Field(
        None,
        ge=0,
        description=(
            "Main channel length along the DEM stream network, from the outlet to "
            "the channel head at the accumulation threshold [km]"
        ),
    )
    channel_slope_m_per_m: float | None = Field(
        None,
        ge=0,
        description=(
            "Main channel slope: (elevation of its source, the channel head, - "
            "outlet elevation) / channel_length_km [m/m]"
        ),
    )
    real_channel_length_km: float | None = Field(
        None,
        ge=0,
        description=(
            "Length of the main channel along BDOT10k streams, counted from the "
            "outlet upstream [km]"
        ),
    )
    cn: float | None = Field(
        None,
        ge=0,
        le=100,
        description=(
            "SCS Curve Number for AMC II: area-weighted over the soil-cover complexes "
            "(land cover x hydrologic soil group)"
        ),
    )
    imperviousness: float | None = Field(
        None, ge=0, le=1, description="Weighted imperviousness fraction [0-1]"
    )
    forest_percent: float | None = Field(
        None, ge=0, le=100, description="Share of forest [%] (Lutz's W)"
    )
    urban_percent: float | None = Field(
        None,
        ge=0,
        le=100,
        description="Share of urbanised (built-up and transport) land [%] (Lutz's U)",
    )
    source: str | None = Field("Hydrograf", description="Data source")
    crs: str | None = Field("EPSG:2180", description="Coordinate reference system")
    vertical_crs: str | None = Field(None, description=VERTICAL_CRS)

    # Shape indices
    compactness_coefficient: float | None = Field(
        None, description="Gravelius compactness coefficient Kc"
    )
    circularity_ratio: float | None = Field(
        None, description="Miller circularity ratio Rc"
    )
    elongation_ratio: float | None = Field(
        None, description="Schumm elongation ratio Re"
    )
    form_factor: float | None = Field(None, description="Horton form factor Ff")
    lemniscate_ratio: float | None = Field(
        None, description="Chorley lemniscate ratio Cl = 0.5*L/A"
    )
    mean_width_km: float | None = Field(None, ge=0, description="Mean width A/L [km]")

    # Relief indices
    relief_ratio_m_per_km: float | None = Field(
        None, description="Relief ratio R = ΔH/√A [m/km]"
    )
    divide_slope_m_per_km: float | None = Field(
        None, description="Divide slope Rp = ΔH/P [m/km]"
    )
    asymmetry_coefficient: float | None = Field(
        None, description="Asymmetry coefficient α = 2*(AL-AP)/A"
    )
    hypsometric_integral: float | None = Field(
        None, ge=0, le=1, description="Hypsometric integral HI"
    )

    # Drainage network indices
    drainage_density_km_per_km2: float | None = Field(
        None, ge=0, description="Drainage density Dd [km/km2]"
    )
    stream_frequency_per_km2: float | None = Field(
        None, ge=0, description="Stream frequency Fs [1/km2]"
    )
    ruggedness_number: float | None = Field(
        None, ge=0, description="Ruggedness number Rn"
    )
    max_strahler_order: int | None = Field(
        None, ge=1, description="Maximum Strahler stream order"
    )
    length_to_centroid_km: float | None = Field(
        None, ge=0, description="Distance from outlet to boundary centroid [km]"
    )
    hydraulic_length_km: float | None = Field(
        None,
        ge=0,
        description=(
            "Longest flow path from the hydraulically most distant point of the "
            "watershed to the outlet [km] "
            "(the value of flow_path_length_km)"
        ),
    )

    # Flow path parameters
    longest_flow_path_km: float | None = Field(
        None,
        ge=0,
        description="Longest flow path from most remote cell to outlet [km]",
    )
    divide_flow_path_km: float | None = Field(
        None,
        ge=0,
        description="Longest flow path from watershed divide (boundary) to outlet "
        "[km]; null when it starts at the head of the longest flow path",
    )
    centroid_flow_path_km: float | None = Field(
        None,
        ge=0,
        description="Flow path from watershed centroid to outlet [km]; null when "
        "the centroid lies outside the watershed",
    )
    flow_path_length_km: float | None = Field(
        None,
        gt=0,
        description=(
            "Longest flow path from the hydraulically most distant point of the "
            "watershed (usually on the divide, possibly on a ridge inside the "
            "watershed) to the outlet, along the "
            "flow directions of the DEM [km]"
        ),
    )
    flow_path_slope_m_per_m: float | None = Field(
        None,
        gt=0,
        description=(
            "(Elevation of the head of the longest flow path, the hydraulically "
            "most distant point of the watershed - "
            "outlet elevation) / flow_path_length_km [m/m]"
        ),
    )
    flow_path_equal_area_slope_m_per_m: float | None = Field(
        None,
        gt=0,
        description=(
            "Equal-area slope of the longitudinal profile of the longest flow path, "
            "the same D8 path as flow_path_length_km on the filled DEM: S = 2A/L², A "
            "the area of the profile above the outlet elevation (trapezoid rule), "
            "Hydrolog's equal_area_slope; Lutz's Jg (KZGW 2017, annex 2, p. 97) "
            "[m/m]; null without the filled DEM or for a profile without positive "
            "area"
        ),
    )
    overland_length_km: float | None = Field(
        None,
        gt=0,
        description=(
            "Overland segment of the longest flow path, from its head (the "
            "hydraulically most distant point) to the first cell of the DEM "
            "stream network at the delineation threshold [km]"
        ),
    )
    overland_slope_m_per_m: float | None = Field(
        None,
        gt=0,
        description="Drop along the overland segment / its length [m/m]",
    )

    @model_validator(mode="before")
    @classmethod
    def either_name(cls, data: Any) -> Any:
        """Take the fields of a request under their old or their present names."""
        return with_present_names(data)


class HypsometricPoint(BaseModel):
    """Single point on hypsometric curve."""

    relative_height: float = Field(..., ge=0, le=1, description="Relative height h/H")
    relative_area: float = Field(..., ge=0, le=1, description="Relative area a/A")


class LandCoverCategory(BaseModel):
    """Single land cover category with statistics."""

    category: str = Field(..., description="Land cover category name")
    area_percent: float = Field(..., ge=0, le=100, description="Share of the area [%]")
    area_m2: float = Field(..., ge=0, description="Area [m2]")
    cn_value: float | None = Field(
        None,
        ge=0,
        le=100,
        description=(
            "CN of the category for AMC II: area-weighted over its soil-cover "
            "complexes, its pieces on each hydrologic soil group (to 0.1); null "
            "without soil groups"
        ),
    )


class LandCoverStats(BaseModel):
    """Land cover statistics for a watershed."""

    categories: list[LandCoverCategory] = Field(
        ..., description="Per-category statistics"
    )
    weighted_cn: float | None = Field(
        None,
        ge=0,
        le=100,
        description=(
            "CN of the watershed for AMC II: area-weighted CN of the soil-cover "
            "complexes, land cover x hydrologic soil group (TR-55; to 0.1); null "
            "without soil groups: there is no default"
        ),
    )
    weighted_imperviousness: float = Field(
        ..., ge=0, le=1, description="Area-weighted imperviousness fraction"
    )
    forest_percent: float = Field(
        ..., ge=0, le=100, description="Share of forest [%] (Lutz's W)"
    )
    urban_percent: float = Field(
        ...,
        ge=0,
        le=100,
        description="Share of urbanised (built-up and transport) land [%] (Lutz's U)",
    )
    hsg_assumed_percent: float | None = Field(
        None,
        ge=0,
        le=100,
        description=(
            "Share of the land cover whose soil group is assumed [%]: the soil data "
            "have a gap there, filled with the nearest group (or with the operator's "
            "group). Null without soil groups or when the database does not record it"
        ),
    )


class HsgCategory(BaseModel):
    """Single HSG category."""

    group: str = Field(..., description="HSG group (A/B/C/D)")
    area_percent: float = Field(..., ge=0, le=100, description="Share of the area [%]")
    area_m2: float = Field(..., ge=0, description="Area [m²]")


class HsgStats(BaseModel):
    """Soil hydrological group statistics."""

    categories: list[HsgCategory] = Field(..., description="Per-group statistics")
    dominant_group: str = Field(..., description="Dominant HSG group")


class WatershedResponse(BaseModel):
    """Watershed delineation result."""

    boundary_geojson: dict[str, Any] = Field(
        ..., description="Watershed boundary as GeoJSON Feature"
    )
    outlet: OutletInfo = Field(..., description="Outlet point information")
    area_km2: float = Field(..., ge=0, description="Watershed area [km2]")
    hydrograph_available: bool = Field(
        ...,
        description="Whether hydrograph generation is available (area <= 250 km2)",
    )
    morphometry: MorphometricParameters | None = Field(
        None,
        description="Full morphometric parameters for hydrological calculations",
    )
    hypsometric_curve: list[HypsometricPoint] | None = Field(
        None, description="Hypsometric curve (if requested)"
    )
    land_cover_stats: LandCoverStats | None = Field(
        None, description="Land cover statistics"
    )
    hsg_stats: HsgStats | None = None
    main_stream_geojson: dict[str, Any] | None = Field(
        None, description="Main stream as GeoJSON LineString (WGS84)"
    )
    longest_flow_path_geojson: dict[str, Any] | None = Field(
        None, description="Longest flow path as GeoJSON Feature (WGS84)"
    )
    divide_flow_path_geojson: dict[str, Any] | None = Field(
        None,
        description="Divide flow path (from boundary) as GeoJSON Feature (WGS84): "
        "only its part up to its first cell on the longest flow path, properties "
        "length_km (whole path) and own_length_km (the part); null when both "
        "paths start at one cell",
    )
    formula_versions: dict[str, int] = Field(
        default_factory=dict,
        description="The formula_version of each of Hydrolog's formulas the "
        "parameters were computed with, by the name of its spec (Nogat CMP-2.8): "
        "tr55_cn for a CN of the soil-cover complexes of the land cover, "
        "equal_area_slope for flow_path_equal_area_slope_m_per_m; empty without "
        "them",
    )


class StreamInfo(BaseModel):
    """Information about the selected stream segment."""

    segment_idx: int = Field(..., description="Stream segment index")
    strahler_order: int | None = Field(None, description="Strahler stream order")
    length_m: float | None = Field(None, ge=0, description="Segment length [m]")
    upstream_area_km2: float | None = Field(
        None, ge=0, description="Upstream catchment area [km2]"
    )


class DelineateNotice(BaseModel):
    """A notice about a delineated watershed, in the form of Nogat AGI-4.2."""

    level: Literal["info", "warning"] = Field(
        ..., description="warning: the result needs the person's attention"
    )
    code: Literal["outlet_far_from_point"] = Field(
        ...,
        description="outlet_far_from_point: the outlet lies more than 500 m from the "
        "point of the request (`snap_distance_m`), at the end of the stream segment "
        "that the water of the point flows down (E7-GAP-04)",
    )
    message: str = Field(..., description="Polish text of the notice")


class DelineateResponse(BaseModel):
    """Full response for watershed delineation endpoint."""

    mode: str = Field(
        ...,
        description=(
            "Delineation mode: 'precomputed' (with threshold) or 'precise' (without)"
        ),
    )
    watershed: WatershedResponse = Field(
        ...,
        description="Watershed delineation results",
    )
    stream: StreamInfo | None = Field(
        None,
        description="Selected stream segment info (precomputed mode only)",
    )
    upstream_segment_indices: list[int] | None = Field(
        None,
        description="Segment indices for MVT stream highlighting",
    )
    display_threshold_m2: int | None = Field(
        None,
        description="Threshold used for upstream_segment_indices (for MVT matching)",
    )
    info_message: str | None = Field(
        None,
        description="User-facing info about parameter changes",
    )
    snap_distance_m: float = Field(
        ...,
        ge=0,
        description="Distance from the point of the request to `watershed.outlet` "
        "[m] (E7-GAP-04): in the precomputed mode the end of the stream segment where "
        "the merged sub-catchments close (after a cascade, a segment of the coarser "
        "threshold); in the precise mode, whose boundary starts at the clicked cell, "
        "the end of the point's segment at 10 000 m2 moved onto the boundary",
    )
    handoff: dict[str, Any] | None = Field(
        None,
        description=(
            "The watershed as a hand-off to Hydrolog's GUI: nogat-handoff/1 "
            "(schemas/nogat/handoff-1.schema.json) carrying hydrolog-network/1, "
            "without rainfall and result (ADR-068), with `attribution` and "
            "`terms_notice` as this response"
        ),
    )
    attribution: list[str] = Field(..., description=DATA_ATTRIBUTION)
    terms_notice: list[str] = Field(..., description=DATA_TERMS_NOTICE)


class DelineatePreviewRequest(DelineateRequest):
    """Request for the delineation preview.

    Same input as precomputed mode of ``watershed delineate``, so
    threshold_m2 is required: precise mode has no preview.
    """

    threshold_m2: int = Field(
        ...,
        gt=0,
        description="Flow accumulation threshold [m2], as in precomputed delineation",
        examples=[10000],
    )


class DelineatePreviewResponse(BaseModel):
    """Sub-catchments a precomputed delineation merges, by depth for animation."""

    threshold_m2: int = Field(
        ...,
        description="Threshold of the sub-catchments (after the floor and cascade)",
    )
    segment_count: int = Field(
        ...,
        ge=1,
        description="Number of sub-catchments the delineation merges",
    )
    catchments: dict[str, Any] = Field(
        ...,
        description=(
            "GeoJSON FeatureCollection (WGS84) with one MultiPolygon per depth "
            "(property depth: drainage links up from the outlet sub-catchment, "
            "0 = outlet), by increasing depth; simplified to about a screen pixel "
            "at the watershed's extent; at most 5000 sub-catchments nearest the outlet"
        ),
    )
    attribution: list[str] = Field(..., description=DATA_ATTRIBUTION)
    terms_notice: list[str] = Field(..., description=DATA_TERMS_NOTICE)


# ===================== NETWORK MODELS =====================


# The id of a point of a network: a letter or a digit, then letters, digits, `_` and
# `-`, at most 16 characters (ADR-080, D12)
NETWORK_POINT_ID_PATTERN = r"^[A-Za-z0-9][A-Za-z0-9_-]{0,15}$"
# Points of one network besides its closing section
NETWORK_MAX_POINTS = 30
# The name of a point goes into the descriptions of the hand-off, which take no control
# characters: printable text with at least one character that is not a space
_NETWORK_NAME_PATTERN = (
    r"^[^\x00-\x1f\x7f-\x9f]*[^\s\x00-\x1f\x7f-\x9f][^\x00-\x1f\x7f-\x9f]*$"
)


class NetworkPoint(BaseModel):
    """A point of a network where the person clicked it (ADR-080)."""

    id: str = Field(
        ...,
        pattern=NETWORK_POINT_ID_PATTERN,
        description="The client's handle of the point, unique in the request without "
        "regard to case: it names the point in the response and in the problems, "
        "never a node of the network",
        examples=["P1"],
    )
    latitude: float = Field(
        ..., ge=-90, le=90, description="Latitude in WGS84 [°]", examples=[51.01538]
    )
    longitude: float = Field(
        ..., ge=-180, le=180, description="Longitude in WGS84 [°]", examples=[15.890496]
    )
    name: str | None = Field(
        None,
        min_length=1,
        max_length=100,
        pattern=_NETWORK_NAME_PATTERN,
        description="Name of the point, which names its node and the elements that "
        "enter it in the hand-off; no control characters",
        examples=["Kamiennik"],
    )


class DelineateNetworkRequest(BaseModel):
    """A closing section and the points above it whose network is delineated."""

    outlet: NetworkPoint = Field(..., description="The closing section")
    points: list[NetworkPoint] = Field(
        ...,
        min_length=0,
        max_length=NETWORK_MAX_POINTS,
        description="Control points above the closing section: tributaries at their "
        "mouths, gauges; none for the closing section alone",
    )
    threshold_m2: int = Field(
        ...,
        ge=DEFAULT_THRESHOLD_M2,
        description="The stream network the points snap to: the threshold of the "
        "streams drawn on the map [m2]",
        examples=[100000],
    )

    @field_validator("points")
    @classmethod
    def ids_unique(
        cls, v: list[NetworkPoint], info: ValidationInfo
    ) -> list[NetworkPoint]:
        """Accept ids that differ from each other and the outlet's, case ignored."""
        outlet = info.data.get("outlet")
        ids = [outlet.id] if isinstance(outlet, NetworkPoint) else []
        seen: set[str] = set()
        repeated: list[str] = []
        for point_id in [*ids, *(point.id for point in v)]:
            if point_id.casefold() in seen:
                repeated.append(point_id)
            seen.add(point_id.casefold())
        if repeated:
            raise ValueError(
                "Identyfikatory punktów muszą się różnić bez względu na wielkość "
                f"liter: {', '.join(repeated)}."
            )
        return v


class NetworkPointInfo(BaseModel):
    """A control point where it lies and its node."""

    id: str = Field(..., description="Id of the point in the request")
    name: str | None = Field(None, description="Name of the point in the request")
    latitude: float = Field(..., description="Centre of its stream cell, WGS84 [°]")
    longitude: float = Field(..., description="Centre of its stream cell, WGS84 [°]")
    snap_distance_m: float = Field(
        ..., ge=0, description="Distance from the click to that centre [m]"
    )
    at_node: bool = Field(
        ...,
        description=(
            "It lies at a node of the network, a confluence of its streams: a point "
            "at most 50 m from one along the stream moves there"
        ),
    )
    node: str = Field(
        ...,
        description="Its node: J1, J2, … at a confluence, P1, P2, … elsewhere",
    )


class NetworkAreaCheck(BaseModel):
    """The two counts of the closing section's catchment that must agree (B5)."""

    watershed_km2: float = Field(
        ...,
        description="The catchment from the units of the graph, less what lies "
        "outside the network [km2]",
    )
    elements_km2: float = Field(..., description="The cells of the elements [km2]")


class NetworkSubcatchmentInfo(BaseModel):
    """A subcatchment of a network with the parameters of a delineated watershed."""

    id: str = Field(..., description="Z1, Z2, … in the order of the hand-off")
    kind: Literal["headwater", "intermediate"] = Field(
        ...,
        description="headwater (a river that enters its node with no reach) or "
        "intermediate (the przyrzecze of a reach)",
    )
    to: str = Field(..., description="The node it flows into")
    point: str | None = Field(
        None,
        description="Id in the request of the point at the node it flows into; none "
        "at a confluence the network makes",
    )
    reach: str | None = Field(None, description="The reach of a przyrzecze")
    watershed: WatershedResponse = Field(
        ..., description="Its boundary, outlet and parameters, as for a watershed"
    )


class NetworkReachInfo(BaseModel):
    """A reach between two nodes of a network."""

    model_config = ConfigDict(validate_by_name=True)

    id: str = Field(..., description="R1, R2, … in the order of the hand-off")
    from_node: str = Field(..., alias="from", description="The node it receives")
    to: str = Field(..., description="The node it flows into")
    length_km: float = Field(
        ..., gt=0, description="Flow distance of its upper end less its lower end's"
    )
    slope_m_per_m: float = Field(
        ..., gt=0, description="Fall of the NMT between its ends over its length"
    )
    slope_method: Literal["nmt", "minimum"] = Field(
        ...,
        description="nmt, or minimum (0.0001) where the NMT does not fall",
    )
    upstream_elevation_m: float | None = Field(
        None, description="The NMT at its upper end [m]"
    )
    downstream_elevation_m: float | None = Field(
        None, description="The NMT at its lower end [m]"
    )
    vector_length_km: float | None = Field(
        None,
        description="Its length along the BDOT10k lines, a check; null where its line "
        "leaves them by more than 25 m",
    )
    geojson: dict[str, Any] = Field(
        ..., description="Its line as a GeoJSON Feature (WGS84), upper end first"
    )


class NetworkJunctionInfo(BaseModel):
    """A node of a network: a point of the request or a confluence."""

    id: str = Field(
        ...,
        description="J1, J2, … at a confluence, P1, P2, … elsewhere, numbered from "
        "the closing section up",
    )
    kind: Literal["confluence", "point", "outlet"] = Field(
        ...,
        description="confluence (made by the network where a branch of points joins), "
        "point (a point of the request) or outlet (the closing section's)",
    )
    point: str | None = Field(None, description="Id in the request of its point")
    name: str | None = Field(None, description="Name of its point in the request")
    latitude: float = Field(..., description="Centre of its cell, WGS84 [°]")
    longitude: float = Field(..., description="Centre of its cell, WGS84 [°]")
    inflows: list[str] = Field(
        ..., description="The nodes it receives, the trunk's first"
    )


class NetworkPlace(BaseModel):
    """A place on the map."""

    latitude: float = Field(..., description="WGS84 [°]")
    longitude: float = Field(..., description="WGS84 [°]")


class NetworkReachNotice(BaseModel):
    """A reach shorter than 200 m or of the minimum slope (reach_short_or_flat)."""

    length_m: float = Field(..., gt=0, description="Its length [m]")
    slope_minimum: bool = Field(
        ..., description="Its NMT does not fall: its slope is the minimum, 0.0001"
    )
    upper_point: str | None = Field(
        None,
        description="Id in the request of the point at its upper node; null at a "
        "confluence the network makes",
    )
    lower: str = Field(..., description="The node it flows into")
    move_to: NetworkPlace | None = Field(
        None,
        description="The centre of the cell above that node on the reach's branch: "
        "the upper point placed there moves to the node and is the confluence, with "
        "no reach. Only from a point into a confluence the network makes",
    )
    lag_min: int | None = Field(
        None,
        description="The lag the hand-off routes a reach of the minimum slope by, "
        "max(1, round(length / 0.5 m/s / 60)) [min]: Muskingum-Cunge cannot route "
        "a flat reach. Null for a reach that falls",
    )


class NetworkNotice(BaseModel):
    """Elements of a network that need the person's attention."""

    code: Literal["over_scs_cn_limit", "reach_short_or_flat"] = Field(
        ...,
        description="over_scs_cn_limit: subcatchments above 250 km2; "
        "reach_short_or_flat: one reach shorter than 200 m or whose NMT does not "
        "fall, which Muskingum-Cunge may not route",
    )
    ids: list[str] = Field(..., min_length=1, description="The ids of the elements")
    reach: NetworkReachNotice | None = Field(
        None, description="The reach of reach_short_or_flat"
    )


class DelineateNetworkResponse(BaseModel):
    """A network of subcatchments, reaches and junctions (ADR-080)."""

    threshold_m2: int = Field(..., description="The network the points snapped to")
    unit_threshold_m2: int = Field(
        ..., description="The sub-catchments the elements are made of [m2]"
    )
    area_km2: float = Field(
        ..., description="The closing section's catchment, exact to the cell [km2]"
    )
    area_check: NetworkAreaCheck = Field(..., description="The check of B5")
    boundary_geojson: dict[str, Any] = Field(
        ..., description="The closing section's boundary as a GeoJSON Feature (WGS84)"
    )
    points: list[NetworkPointInfo] = Field(
        ...,
        description="The closing section, then the points in the order of the request",
    )
    subcatchments: list[NetworkSubcatchmentInfo] = Field(...)
    reaches: list[NetworkReachInfo] = Field(...)
    junctions: list[NetworkJunctionInfo] = Field(...)
    vertical_crs: str | None = Field(None, description=VERTICAL_CRS)
    notices: list[NetworkNotice] = Field(
        ...,
        description="Subcatchments above 250 km2, reaches shorter than 200 m or of "
        "the minimum slope",
    )
    handoff: dict[str, Any] = Field(
        ...,
        description="The network as a hand-off to Hydrolog's GUI: nogat-handoff/1 "
        "with node_provenance, carrying hydrolog-network/1 without rainfall, time "
        "step, result and the sections of the reaches, with `attribution` and "
        "`terms_notice` as this response",
    )
    attribution: list[str] = Field(..., description=DATA_ATTRIBUTION)
    terms_notice: list[str] = Field(..., description=DATA_TERMS_NOTICE)


class NetworkPreviewPointInfo(NetworkPointInfo):
    """A control point of a previewed network where it snapped and its node."""

    inside_unit: bool = Field(
        ...,
        description=(
            "It lies inside its sub-catchment of 1 ha, not at its outlet: the "
            "characteristics split that sub-catchment by the raster, the preview's "
            "outlines of the elements on both sides follow the whole of it"
        ),
    )


class NetworkPreviewSubcatchmentInfo(BaseModel):
    """A subcatchment of a previewed network: its place in the tree and its area."""

    id: str = Field(..., description="Z1, Z2, … as the characteristics name it")
    kind: Literal["headwater", "intermediate"] = Field(
        ...,
        description="headwater (a river that enters its node with no reach) or "
        "intermediate (the przyrzecze of a reach)",
    )
    to: str = Field(..., description="The node it flows into")
    point: str | None = Field(
        None,
        description="Id in the request of the point at the node it flows into; none "
        "at a confluence the network makes",
    )
    reach: str | None = Field(None, description="The reach of a przyrzecze")
    area_km2: float = Field(
        ...,
        ge=0,
        description="Its area, exact to the cell, as the characteristics give it [km2]",
    )
    outline_approximate: bool = Field(
        ...,
        description="It holds a part of a sub-catchment that a point splits: its "
        "outline follows the whole sub-catchment or leaves it out",
    )
    boundary_geojson: dict[str, Any] | None = Field(
        None,
        description="Its outline from the sub-catchment polygons as a GeoJSON Feature "
        "(WGS84); null when it holds none (only a part of a split sub-catchment)",
    )


class NetworkPreviewReachInfo(BaseModel):
    """A reach of a previewed network."""

    model_config = ConfigDict(validate_by_name=True)

    id: str = Field(..., description="R1, R2, … as the characteristics name it")
    from_node: str = Field(..., alias="from", description="The node it receives")
    to: str = Field(..., description="The node it flows into")
    length_km: float | None = Field(
        None,
        description="Flow distance of its upper end less its lower end's, as the "
        "characteristics give it; null without the flow distances of the graph",
    )
    geojson: dict[str, Any] | None = Field(
        None,
        description="The stream lines of its sub-catchments between its ends as a "
        "GeoJSON Feature (WGS84), upper end first; null where one is missing",
    )


class DelineateNetworkPreviewResponse(BaseModel):
    """A network composed on the catchment graph, before it is measured (ADR-081)."""

    threshold_m2: int = Field(..., description="The network the points snapped to")
    unit_threshold_m2: int = Field(
        ..., description="The sub-catchments the elements are made of [m2]"
    )
    area_km2: float = Field(
        ..., description="The closing section's catchment, exact to the cell [km2]"
    )
    points: list[NetworkPreviewPointInfo] = Field(
        ...,
        description="The closing section, then the points in the order of the request",
    )
    subcatchments: list[NetworkPreviewSubcatchmentInfo] = Field(...)
    reaches: list[NetworkPreviewReachInfo] = Field(...)
    junctions: list[NetworkJunctionInfo] = Field(...)
    notices: list[NetworkNotice] = Field(
        ...,
        description="Subcatchments above 250 km2, reaches shorter than 200 m or of "
        "the minimum slope (the slope from the NMT at the ends, as the full run's)",
    )
    attribution: list[str] = Field(..., description=DATA_ATTRIBUTION)
    terms_notice: list[str] = Field(..., description=DATA_TERMS_NOTICE)


# ===================== HYDROGRAPH MODELS =====================


CUSTOM_PRECIPITATION_MAX_STEPS = 2000

# A line of a provider as a series brings it from its file (Nogat DEV §20): the longest
# line of the standard's table has about 330 characters
SeriesLine = Annotated[str, StringConstraints(max_length=1000)]


class CustomPrecipitation(BaseModel):
    """
    User-supplied rainfall series replacing the design storm.

    Attributes
    ----------
    timestep_min : float
        Length of every interval of the series [min], > 0
    depths_mm : list[float]
        Rainfall depth in each interval [mm], >= 0, 1-2000 values
    derived_from : str, optional
        The provider's data the series came from, so that the products made with it
        carry their lines (Nogat DEV §20; ADR-083): ``"imgw"`` and ``"chmu"`` for a
        series of IMGW-PIB's archives or of ČHMÚ's open data, as Obserwator's series
        export holds them
    attribution : list[str]
        The attribution lines of the file the series was read from, unchanged
    terms_notice : list[str]
        The terms lines of the file the series was read from, unchanged
    """

    timestep_min: float = Field(
        ..., description="Interval length of the series [min]", examples=[10]
    )
    depths_mm: list[float] = Field(
        ...,
        description="Rainfall depth per interval [mm]",
        examples=[[0.5, 2.0, 6.5, 3.0, 1.0]],
    )
    derived_from: Literal["imgw", "chmu"] | None = Field(
        None,
        description="The data the series came from, edited or not: `imgw` and "
        "`chmu`, a series of IMGW-PIB's archives (danepubliczne.imgw.pl) or of "
        "ČHMÚ's open data, such as Obserwator's series export "
        "(`obserwator-series-csv`) holds. The response and its hand-off then carry "
        "those data's `attribution` and `terms_notice` (Nogat DEV §20); null for "
        "the user's own data, a copy of the design hyetograph among them",
    )
    attribution: list[SeriesLine] = Field(
        default_factory=list,
        max_length=20,
        description="The attribution lines of the file the series was read from, "
        "unchanged (the column `attribution` of Obserwator's series export): each "
        "must be a line of the data `derived_from` names, else 400 `validation_error` "
        "with reason `unknown_attribution_line`",
    )
    terms_notice: list[SeriesLine] = Field(
        default_factory=list,
        max_length=20,
        description="The terms lines of the file the series was read from, "
        "unchanged (the column `terms_notice` of Obserwator's series export), "
        "checked as `attribution`",
    )

    @field_validator("timestep_min")
    @classmethod
    def timestep_positive(cls, v: float) -> float:
        """Accept an interval length above 0 and up to one day [min]."""
        if not v > 0:
            raise ValueError("Krok czasowy szeregu opadu musi być większy od 0 min.")
        if v > 1440:
            raise ValueError(
                "Krok czasowy szeregu opadu nie może przekraczać 1440 min (1 doba)."
            )
        return v

    @field_validator("depths_mm")
    @classmethod
    def depths_valid(cls, v: list[float]) -> list[float]:
        """Accept 1 to the maximum number of finite depths >= 0 with a positive sum."""
        if not v:
            raise ValueError("Szereg opadu musi zawierać co najmniej jedną wartość.")
        if len(v) > CUSTOM_PRECIPITATION_MAX_STEPS:
            raise ValueError(
                f"Szereg opadu może mieć najwyżej {CUSTOM_PRECIPITATION_MAX_STEPS} "
                f"wartości (podano {len(v)})."
            )
        for i, depth in enumerate(v, start=1):
            if not math.isfinite(depth) or depth < 0:
                raise ValueError(
                    f"Wysokość opadu musi być liczbą nieujemną (krok {i}: {depth})."
                )
        if sum(v) <= 0:
            raise ValueError("Suma opadu w szeregu musi być większa od 0 mm.")
        return v


class MorphometryOrigin(BaseModel):
    """
    Where the pre-computed morphometry of a hydrograph request came from.

    The interface sends the morphometry of a delineation; it names the outlet of the
    watershed and the fields the person changed since (the advanced mode), which the
    hand-off of the response gives as the provenance of the watershed.

    Attributes
    ----------
    latitude : float
        Outlet latitude of the delineated watershed in WGS84
    longitude : float
        Outlet longitude of the delineated watershed in WGS84
    changed : list[str]
        Fields of the morphometry the person changed after the delineation
    """

    latitude: float = Field(
        ..., ge=-90, le=90, description="Outlet latitude of the delineated watershed"
    )
    longitude: float = Field(
        ..., ge=-180, le=180, description="Outlet longitude of the delineated watershed"
    )
    changed: list[str] = Field(
        default_factory=list,
        description="Fields of `morphometry` the person changed after the delineation",
        examples=[["cn"]],
    )

    @field_validator("changed")
    @classmethod
    def morphometry_fields(cls, v: list[str]) -> list[str]:
        """Accept the names of fields of the morphometry, each once."""
        v = [present_name(name) for name in v]
        for name in v:
            if name not in MorphometricParameters.model_fields:
                raise ValueError(f"Nieznane pole morfometrii: {name}.")
        if len(set(v)) != len(v):
            raise ValueError("Pole morfometrii podano więcej niż raz.")
        return v


class HydrographRequest(BaseModel):
    """
    Request model for hydrograph generation.

    Attributes
    ----------
    latitude : float
        Latitude in WGS84 (decimal degrees)
    longitude : float
        Longitude in WGS84 (decimal degrees)
    duration_min : float, optional
        Duration of the design storm [min], up to 72 h; required with
        ``precipitation_mm`` unless custom_precipitation is given
    precipitation_mm : float, optional
        The user's design rainfall depth P for that duration [mm], > 0 and below the
        envelope of the world's greatest point rainfalls; required with
        ``duration_min`` unless custom_precipitation is given
    timestep_min : float, optional
        Time step for calculations [min], default 5.0 (ignored for a custom series);
        it divides the duration
    tc_method : str, optional
        Time of concentration method ('kirpich', 'nrcs', 'giandotti', 'faa', 'kerby',
        'kerby_kirpich'), default 'nrcs'; Hydrolog computes it from the inputs the
        method's source defines
    tc_runoff_coeff : float, optional
        FAA's runoff coefficient C, required by the 'faa' method; never derived
    tc_retardance : float, optional
        Kerby's retardance N, required by 'kerby' and 'kerby_kirpich'; never derived
    hyetograph_type : str, optional
        Hyetograph type ('beta', 'block'), default 'beta'
    uh_model : str, optional
        Unit hydrograph model ('scs', 'snyder', 'nash'), default 'scs'
    snyder_ct : float, optional
        Snyder time coefficient Ct (used when uh_model='snyder')
    snyder_cp : float, optional
        Snyder peak coefficient Cp (used when uh_model='snyder')
    nash_estimation : str, optional
        Nash parameter estimation method ('from_lutz', 'from_urban_regression'),
        default 'from_lutz'
    amc : {'I', 'II', 'III'}, optional
        Antecedent moisture condition applied to CN, default 'II'
    custom_precipitation : CustomPrecipitation, optional
        Own rainfall series; replaces the design depth and the hyetograph
    morphometry_origin : MorphometryOrigin, optional
        Outlet and changed fields of the delineation `morphometry` came from
    areal_reduction_factor : float, optional
        The user's own areal reduction factor of the design depth (0, 1]; none
    """

    # A field the command does not have is refused, never ignored: an ignored storm or
    # shape would give the hydrograph of another one
    model_config = ConfigDict(extra="forbid")

    latitude: float = Field(
        ...,
        ge=-90,
        le=90,
        description="Latitude in WGS84 (decimal degrees)",
        examples=[52.23],
    )
    longitude: float = Field(
        ...,
        ge=-180,
        le=180,
        description="Longitude in WGS84 (decimal degrees)",
        examples=[21.01],
    )
    duration_min: float | None = Field(
        None,
        gt=0,
        le=MAX_DURATION_MIN,
        allow_inf_nan=False,
        description="Duration of the design storm [min], up to 72 h (4320 min), a "
        "whole number of `timestep_min` steps; required with `precipitation_mm` "
        "unless custom_precipitation is given",
        examples=[60],
    )
    precipitation_mm: float | None = Field(
        None,
        gt=0,
        allow_inf_nan=False,
        description="The design rainfall depth P [mm] of the storm, which the user "
        "enters for `duration_min` (a quantile of a design standard, a station "
        "statistic, ...), as the mean over the catchment; Hydrograf holds no "
        "precipitation data (ADR-099). Above 0 and at most the envelope of the "
        "world's greatest observed point rainfalls for the duration, 422 · D^0.475 mm "
        "with D in hours (Jennings 1950; 422 mm for 1 h), else 400 "
        "`validation_error`; required with `duration_min` unless custom_precipitation "
        "is given",
        examples=[45.0],
    )
    timestep_min: float = Field(
        5.0,
        ge=1,
        le=60,
        description="Time step for calculations [min]. The duration of the design "
        "storm must be a whole number of steps (Hydrolog ADR-0046; the default 5 "
        "min divides every duration of whole minutes that ends in 0 or 5), "
        "otherwise 400 storm_not_whole_steps",
    )
    tc_method: str = Field(
        "nrcs",
        pattern=r"^(kirpich|nrcs|giandotti|faa|kerby|kerby_kirpich)$",
        description="Time of concentration method",
    )
    hyetograph_type: Literal["beta", "block"] = Field(
        "beta",
        description="Hyetograph distribution type: Beta (hyetograph_alpha, "
        "hyetograph_beta) or block. Euler type II, which needs a depth-duration "
        "curve, is given as an own series (custom_precipitation)",
    )
    hyetograph_alpha: float = Field(
        2.0, gt=0, le=20, description="Beta hyetograph alpha parameter"
    )
    hyetograph_beta: float = Field(
        5.0, gt=0, le=20, description="Beta hyetograph beta parameter"
    )
    uh_model: Literal["scs", "snyder", "nash"] = Field(
        "scs",
        description="Unit hydrograph model ('scs', 'snyder', or 'nash')",
    )
    snyder_ct: float | None = Field(
        None,
        gt=0,
        description="Snyder time coefficient Ct (default 1.5 if not provided)",
    )
    snyder_cp: float | None = Field(
        None,
        gt=0,
        le=1,
        description="Snyder peak coefficient Cp (default 0.6 if not provided)",
    )
    nash_estimation: Literal["from_lutz", "from_urban_regression"] = Field(
        "from_lutz",
        description="Nash parameter estimation method",
    )
    tc_runoff_coeff: float | None = Field(
        None,
        gt=0.0,
        le=1.0,
        description="Runoff coefficient C of the FAA method (0 < C <= 1; FAA 1970, "
        "AC 150/5320-5B, table I). Required by tc_method 'faa', never derived; "
        "without it the request gets 400 tc_inputs_missing.",
    )
    tc_retardance: float | None = Field(
        None,
        ge=0.02,
        le=0.8,
        description="Kerby retardance coefficient N (0.02 smooth impervious - 0.8 "
        "dense grass, forest; Kerby 1959, TxDOT Hydraulic Design Manual). Required "
        "by tc_method 'kerby' and 'kerby_kirpich', never derived; without it the "
        "request gets 400 tc_inputs_missing.",
    )
    morphometry: MorphometricParameters | None = Field(
        None,
        description="Pre-computed morphometry (skips watershed delineation); its "
        "area_km2 has the limit of a delineated catchment (area_limit_km2 of "
        "`hydrograph scenarios`, 422 above it). The names of Nogat's data model are "
        "read as well: `forest_percent`, `urban_percent`, `relief_ratio_m_per_km`, "
        "`divide_slope_m_per_km`",
    )
    amc: Literal["I", "II", "III"] = Field(
        "II",
        description="Antecedent moisture condition: I dry, II average, III wet",
    )
    custom_precipitation: CustomPrecipitation | None = Field(
        None,
        description="Own rainfall series; replaces the design depth and the "
        "hyetograph (duration_min, precipitation_mm, areal_reduction_factor, "
        "hyetograph_* and timestep_min are then ignored)",
    )
    morphometry_origin: MorphometryOrigin | None = Field(
        None,
        description="Where `morphometry` came from: the outlet of the delineated "
        "watershed and the fields the person changed since; the hand-off of the "
        "response names them (without it, it gives the morphometry as the user's)",
    )
    areal_reduction_factor: float | None = Field(
        None,
        gt=0,
        le=1,
        description="The user's own areal reduction factor of the design depth "
        "(0 < ARF <= 1): the depth used is `precipitation_mm` times ARF, a point "
        "depth reduced to the catchment. Null (default): no reduction; Hydrograf "
        "never estimates the factor itself (ADR-069, ADR-099). Ignored with "
        "`custom_precipitation`",
        examples=[0.95],
    )

    @field_validator("precipitation_mm")
    @classmethod
    def depth_below_record(cls, v: float | None, info: ValidationInfo) -> float | None:
        """Refuse a depth above the world's greatest point rainfalls of its duration."""
        duration_min = info.data.get("duration_min")
        if v is None or duration_min is None:
            return v
        error = record_depth_error(v, duration_min)
        if error:
            raise ValueError(error)
        return v

    @model_validator(mode="after")
    def design_storm_or_custom(self) -> "HydrographRequest":
        """Require a design storm (depth and duration) or an own series."""
        if self.custom_precipitation is None and (
            self.precipitation_mm is None or self.duration_min is None
        ):
            raise ValueError(
                "Podaj opad projektowy (precipitation_mm) i czas jego trwania "
                "(duration_min) albo własny szereg opadu (custom_precipitation)."
            )
        return self


class PrecipitationInfo(BaseModel):
    """Precipitation event information."""

    source: Literal["depth", "custom"] = Field(
        ...,
        description="Rainfall origin: `depth`, the user's design depth in the "
        "request's hyetograph, or `custom`, an own series",
    )
    total_mm: float = Field(
        ...,
        ge=0,
        description="Total precipitation used [mm]: `design_depth_mm` times "
        "`areal_reduction_factor` when one was given, or the sum of the series",
    )
    design_depth_mm: float | None = Field(
        None,
        ge=0,
        description="The design depth the request gave (`precipitation_mm`) before "
        "any areal reduction [mm]; null for a custom series",
    )
    areal_reduction_factor: float | None = Field(
        None,
        description="The user's areal reduction factor applied to the design "
        "depth (null: no reduction, and for a custom series)",
    )
    duration_min: float = Field(..., ge=0, description="Duration [min]")
    timestep_min: float = Field(..., ge=0, description="Time step [min]")
    times_min: list[float] = Field(..., description="Time values [min]")
    intensities_mm: list[float] = Field(..., description="Precipitation depths [mm]")
    effective_mm: list[float] = Field(
        default_factory=list,
        description="Effective precipitation depths per timestep [mm]",
    )


class HydrographInfo(BaseModel):
    """Hydrograph results."""

    times_min: list[float] = Field(..., description="Time values [min]")
    discharge_m3_per_s: list[float] = Field(..., description="Discharge values [m3/s]")
    peak_discharge_m3_per_s: float = Field(
        ..., ge=0, description="Peak discharge [m3/s]"
    )
    time_to_peak_min: float = Field(..., ge=0, description="Time to peak [min]")
    total_volume_m3: float = Field(..., ge=0, description="Total runoff volume [m3]")


class WaterBalance(BaseModel):
    """Water balance information from SCS-CN calculation."""

    total_precip_mm: float = Field(..., ge=0, description="Total precipitation [mm]")
    total_effective_mm: float = Field(
        ..., ge=0, description="Effective precipitation [mm]"
    )
    runoff_coefficient: float = Field(
        ..., ge=0, le=1, description="Runoff coefficient [-]"
    )
    cn_used: float = Field(
        ..., ge=0, le=100, description="Curve Number used (adjusted for AMC)"
    )
    retention_mm: float = Field(..., ge=0, description="Maximum retention S [mm]")
    initial_abstraction_mm: float = Field(
        ..., ge=0, description="Initial abstraction Ia [mm]"
    )


class HydrographMetadata(BaseModel):
    """Metadata for hydrograph generation."""

    tc_min: float | None = Field(None, ge=0, description="Time of concentration [min]")
    tc_method: str | None = Field(None, description="TC calculation method used")
    hyetograph_type: str | None = Field(
        ..., description="Hyetograph type used (null for a custom series)"
    )
    amc: Literal["I", "II", "III"] = Field(
        "II", description="Antecedent moisture condition applied to CN"
    )
    uh_model: str = Field("scs", description="Unit hydrograph model")
    nash_estimation: str | None = Field(None, description="Nash estimation method")
    nash_n: float | None = Field(None, description="Nash N parameter")
    nash_k_min: float | None = Field(None, description="Nash K parameter [min]")
    nash_forest_percent: float | None = Field(
        None, description="Share of forest W in Lutz's estimation [%]"
    )
    nash_urban_percent: float | None = Field(
        None, description="Share of urbanised land U in Lutz's estimation [%]"
    )
    nash_urban_fraction: float | None = Field(
        None, description="Urbanization index used [0-1]"
    )
    nash_effective_precip_mm: float | None = Field(
        None, description="Effective precip used for Nash urban regression [mm]"
    )
    nash_duration_h: float | None = Field(
        None, description="Duration used for Nash urban regression [h]"
    )


class HydrographNotice(BaseModel):
    """A warning of Hydrolog about the computation of a hydrograph (E5b-06).

    The envelope's ``notices`` carry them, identical ones once, in the order Hydrolog
    gave them: a value outside the applicability range of the method of the time of
    concentration, of the unit hydrograph (the area, Ct and Cp, N and K, the time step
    against its time to peak), of Lutz's estimation or of the AMC conversion of the
    CN, or outside a range that awaits a published source.
    """

    level: Literal["info", "warning"] = Field(
        ..., description="The level of the code in Hydrolog's registry of notices"
    )
    code: str = Field(
        ...,
        description="The code of Hydrolog's notice (hydrolog.NOTICES), "
        "e.g. outside_applicability for a value outside the applicability range "
        "of a method; or Hydrograf's own deprecated, for a request field given "
        "under the name Hydrograf 0.9.0 removes",
    )
    message: str = Field(
        ...,
        description="Polish text of the code, filled from the warning's details "
        "(core/hydrolog_notices.py); Hydrolog's English message for a code "
        "Hydrograf does not word",
    )


class ComputedWith(BaseModel):
    """The tool that computed a result (Nogat DAT-7.3).

    Attributes
    ----------
    tool : str
        The tool's name in the ecosystem
    version : str
        Its version
    formula_versions : dict[str, int]
        The formula_version of each of its formulas behind the result
    """

    tool: str = Field(..., description="The tool's name", examples=["hydrolog"])
    version: str = Field(..., description="Its version")
    formula_versions: dict[str, int] = Field(
        ..., description="The formula_version of each formula behind the result"
    )


class HydrographResponse(BaseModel):
    """
    Full response for hydrograph generation endpoint.

    Attributes
    ----------
    watershed : WatershedResponse
        Watershed information with morphometry
    precipitation : PrecipitationInfo
        Precipitation event details
    hydrograph : HydrographInfo
        Generated hydrograph data
    water_balance : WaterBalance
        Water balance from SCS-CN
    metadata : HydrographMetadata
        Calculation metadata
    handoff : dict
        The watershed, its rainfall, runoff and result as a hand-off to Hydrolog
    attribution : list[str]
        The lines the terms of the providers of its data require (Nogat DEV §20)
    terms_notice : list[str]
        The links to the terms of the same providers (Nogat DEV-20.7)
    computed_with : ComputedWith
        The tool, its version and the versions of its formulas (Nogat DAT-7.3)
    formula_versions : dict[str, int]
        The formula_version of each of Hydrolog's formulas it depends on
    """

    watershed: WatershedResponse | None = Field(
        None, description="Watershed information (omitted in fast mode)"
    )
    precipitation: PrecipitationInfo = Field(..., description="Precipitation event")
    hydrograph: HydrographInfo = Field(..., description="Generated hydrograph")
    water_balance: WaterBalance = Field(..., description="Water balance")
    metadata: HydrographMetadata = Field(..., description="Calculation metadata")
    handoff: dict[str, Any] = Field(
        ...,
        description=(
            "The watershed with the rainfall, runoff and unrounded result of this "
            "computation as a hand-off to Hydrolog's GUI: nogat-handoff/1 "
            "(schemas/nogat/handoff-1.schema.json) carrying hydrolog-network/1 "
            "(ADR-068), with `attribution` and `terms_notice` as this response"
        ),
    )
    attribution: list[str] = Field(
        ...,
        description=(
            "The lines the terms of its data's providers require on every product "
            "made with this result, verbatim, to show with it and to carry on (Nogat "
            "DEV §20, ADR-083), in the order of DEV-20.4: for an own series of "
            "IMGW-PIB's archives or of ČHMÚ's open data (`derived_from` `imgw`, "
            "`chmu`) the source and the note that the data were processed; then G "
            "for the GUGiK products of a watershed Hydrograf delineated (NMT, "
            "BDOT10k) with the years their data were created and the days they were "
            "downloaded, and SG for its soil groups; empty for the user's design "
            "depth or own series with the user's own watershed"
        ),
    )
    terms_notice: list[str] = Field(
        ...,
        description=(
            "The links to the terms of the same providers, one line each (Nogat "
            "DEV-20.7): for IMGW-PIB's archives the link to the terms of "
            "danepubliczne.imgw.pl; shown right after `attribution`; ČHMÚ's data, G "
            "and SG need none"
        ),
    )
    computed_with: ComputedWith = Field(..., description="What computed the hydrograph")
    formula_versions: dict[str, int] = Field(
        ...,
        description=(
            "The formula_version of each of Hydrolog's formulas the hydrograph "
            "depends on, by the name of its spec, sorted (Nogat CMP-2.8): the "
            "hyetograph, the SCS-CN retention and runoff, the AMC conversion, the "
            "time of concentration and the unit "
            "hydrograph or the estimation of Nash's n and K, the convolution, and on "
            "the full path those of the delineated watershed "
            "(`watershed.formula_versions`)"
        ),
    )


# ===================== TERRAIN PROFILE MODELS =====================


class TerrainProfileRequest(BaseModel):
    """Request model for terrain profile extraction."""

    geometry: dict[str, Any] = Field(..., description="GeoJSON LineString geometry")
    n_samples: int = Field(100, ge=2, le=1000, description="Number of sample points")


class TerrainProfileResponse(BaseModel):
    """Response model for terrain profile."""

    distances_m: list[float] = Field(..., description="Cumulative distances [m]")
    elevations_m: list[float | None] = Field(
        ...,
        description="Elevations [m a.s.l.]; null at the samples that dem_gaps marks",
    )
    vertical_crs: str | None = Field(None, description=VERTICAL_CRS)
    dem_gaps: list[bool] = Field(
        ...,
        description="True at each sample where the DEM has no data (off its extent): "
        "a gap of the profile, not an elevation",
    )
    total_length_m: float = Field(..., ge=0, description="Total line length [m]")
    attribution: list[str] = Field(
        ...,
        description=(
            "G of the NMT the elevations come from (Nogat DEV §20, ADR-083), once"
        ),
    )
    terms_notice: list[str] = Field(
        ...,
        description="The terms-of-use lines of the same provider, after `attribution`",
    )


# ===================== POINT IDENTIFICATION MODELS =====================


class IdentifyPointRequest(BaseModel):
    """Query parameters of the identification of one map point (GET)."""

    latitude: float = Field(
        ...,
        ge=-90,
        le=90,
        description="Latitude in WGS84 (decimal degrees)",
        examples=[51.0376],
    )
    longitude: float = Field(
        ...,
        ge=-180,
        le=180,
        description="Longitude in WGS84 (decimal degrees)",
        examples=[16.1723],
    )
    threshold_m2: int | None = Field(
        None,
        gt=0,
        description=(
            "Flow accumulation threshold [m2] of the sub-catchment network to read "
            "(the flow lines on the map); raised to 10000, the default, if lower"
        ),
        examples=[100000],
    )


class PointPl2000(BaseModel):
    """The point in PL-2000, in the zone of its longitude."""

    zone: int = Field(
        ...,
        ge=5,
        le=8,
        description="Zone: 5 west of 16.5°E, 6 to 19.5°E, 7 to 22.5°E, 8 east of it",
    )
    epsg: int = Field(..., description="EPSG code of the zone, 2176 to 2179")
    easting_m: float = Field(
        ...,
        description="Easting [m], Y of Polish surveying; starts with the zone number",
    )
    northing_m: float = Field(..., description="Northing [m], X of Polish surveying")


class PointCoordinates(BaseModel):
    """The point in WGS84, PL-1992 and PL-2000 (Polish grids only)."""

    latitude: float = Field(..., description="Latitude in WGS84 [°]")
    longitude: float = Field(..., description="Longitude in WGS84 [°]")
    easting_m: float = Field(
        ..., description="PL-1992 (EPSG:2180) easting [m], Y of Polish surveying"
    )
    northing_m: float = Field(
        ..., description="PL-1992 (EPSG:2180) northing [m], X of Polish surveying"
    )
    pl2000: PointPl2000 = Field(..., description="PL-2000 (EPSG:2176 to 2179)")


class PointStream(BaseModel):
    """Nearest BDOT10k stream line to the point, at most 5 km away."""

    name: str | None = Field(None, description="Name (BDOT10k), null if unnamed")
    layer_type: str = Field(
        ..., description="BDOT10k layer: SWRS river, SWKN canal, SWRM ditch"
    )
    distance_m: float = Field(..., ge=0, description="Distance from the point [m]")


class PointWaterBody(BaseModel):
    """BDOT10k water body polygon (lake, pond, wide river) containing the point."""

    name: str | None = Field(None, description="Name (BDOT10k NAZWA), null if unnamed")
    kind: str | None = Field(
        None, description="Kind of water (BDOT10k RODZAJ), e.g. 'woda stojąca'"
    )


class PointLandCover(BaseModel):
    """Land cover at the point."""

    category: str = Field(
        ..., description="Land cover category, as in land_cover_stats"
    )
    bdot_class: str | None = Field(
        None, description="Source of the row: BDOT10k layer, e.g. PTLZ or PTZB:..."
    )
    cn: int | None = Field(
        None,
        description=(
            "CN for AMC II (average) of the land cover on the soil group of the "
            "point, as in the catchment CN; null without a soil group"
        ),
    )
    cn_amc_i: int | None = Field(
        None, description="CN for AMC I (dry), converted from cn by Hydrolog"
    )
    cn_amc_iii: int | None = Field(
        None, description="CN for AMC III (wet), converted from cn by Hydrolog"
    )
    imperviousness: float | None = Field(
        None, description="Impervious fraction of the category (0-1)"
    )


class PointDepression(BaseModel):
    """Terrain depression (blue spot) containing the point."""

    max_depth_m: float = Field(..., description="Maximum depth of the depression [m]")
    mean_depth_m: float | None = Field(None, description="Mean depth [m]")
    area_m2: float = Field(..., description="Area of the depression [m2]")
    volume_m3: float = Field(..., description="Volume of the depression [m3]")


class PointSubcatchment(BaseModel):
    """Precomputed sub-catchment containing the point and its stream segment."""

    threshold_m2: int = Field(
        ..., description="Flow accumulation threshold of the network [m2]"
    )
    segment_idx: int = Field(..., description="Stream segment index")
    area_km2: float = Field(..., description="Area of the sub-catchment [km2]")
    upstream_area_km2: float | None = Field(
        None,
        description=(
            "Catchment area at the segment's downstream end [km2], as a "
            "precomputed delineation from this sub-catchment"
        ),
    )
    strahler_order: int | None = Field(None, description="Strahler order")
    segment_length_m: float | None = Field(None, description="Segment length [m]")
    is_real_stream: bool | None = Field(
        None,
        description="Segment matched to a BDOT10k stream; null if not matched",
    )
    channel_length_km: float | None = Field(
        None,
        description=(
            "Main channel length [km] of the catchment at the segment's downstream "
            "end, as channel_length_km of a delineated watershed; null without the "
            "in-memory catchment graph"
        ),
    )
    distance_to_outlet_km: float | None = Field(
        None,
        description=(
            "Flow distance [km] from the segment's downstream end to the outlet of "
            "the network, where the water leaves the data area (not necessarily a "
            "river mouth); null without the in-memory catchment graph"
        ),
    )


class IdentifyPointResponse(BaseModel):
    """What Hydrograf knows at a point; a member is null where its source is empty."""

    coordinates: PointCoordinates = Field(..., description="The point")
    elevation_m: float = Field(
        ..., description="Terrain elevation of the DEM [m a.s.l.]"
    )
    vertical_crs: str | None = Field(None, description=VERTICAL_CRS)
    slope_percent: float | None = Field(
        None, description="Terrain slope of the DEM [%]"
    )
    stream: PointStream | None = Field(
        None, description="Nearest BDOT10k stream, at most 5 km away"
    )
    water_body: PointWaterBody | None = Field(
        None, description="BDOT10k water body containing the point"
    )
    land_cover: PointLandCover | None = Field(None, description="Land cover")
    soil_hsg: str | None = Field(
        None, description="Hydrologic soil group (A, B, C or D)"
    )
    depression: PointDepression | None = Field(
        None, description="Terrain depression containing the point"
    )
    subcatchment: PointSubcatchment | None = Field(
        None, description="Sub-catchment of the precomputed network at the point"
    )
    attribution: list[str] = Field(
        ...,
        description=(
            "G of the GUGiK products of the members given (NMT, BDOT10k) and SG "
            "with a soil group (Nogat DEV §20, ADR-083), each once"
        ),
    )
    terms_notice: list[str] = Field(
        ...,
        description="The terms-of-use lines of the same providers, after `attribution`",
    )


# ===================== FEEDBACK MODELS =====================

# Most bytes a report's context may take as JSON (Nogat DEV-15.12: 100 KB)
FEEDBACK_CONTEXT_MAX_BYTES = 100_000


class FeedbackContext(BaseModel):
    """What the interface adds to a report by itself (Nogat DEV-15.12).

    The view and its parameters only: never a contact, an address, the browser or the
    page's URL. The server adds ``app_version`` when it stores the report.
    """

    model_config = ConfigDict(extra="forbid")

    view: str = Field(
        ...,
        min_length=1,
        max_length=100,
        description="The view the report was sent from: the map mode `browse`, "
        "`select`, `network`, `profile` or `identify`",
    )
    provider: str | None = Field(
        None,
        max_length=100,
        description="The provider of the view's station, e.g. `IMGW`; null without one",
    )
    station_code: str | None = Field(
        None,
        max_length=100,
        description="The station of the view as its provider writes it; null without "
        "one. A member `station`, `<provider>:<code>`, is read in its place",
    )
    parameters: dict[str, Any] = Field(
        default_factory=dict,
        description="The view's parameters: the map, the selected point, the "
        "catchment and the hydrograph settings",
    )

    @model_validator(mode="before")
    @classmethod
    def code_of_station(cls, data: Any) -> Any:
        """Take a station given in one text by its provider and code (Nogat DAT-2.1)."""
        if not isinstance(data, dict) or "station" not in data:
            return data
        station = data["station"]
        rest = {k: v for k, v in data.items() if k != "station"}
        if station is None or rest.get("station_code") is not None:
            return rest
        if not isinstance(station, str):
            return data
        provider, separator, code = station.partition(":")
        if not separator:
            return {**rest, "station_code": station}
        return {**rest, "provider": provider, "station_code": code}


class FeedbackRequest(BaseModel):
    """A report of „Zgłoś uwagę” (Nogat DEV-15.12): the text and the view's context.

    Any other member, such as the `contact`, `page_url` or `diagnostics` of the form
    before ADR-084, is refused.
    """

    model_config = ConfigDict(extra="forbid")

    message: str = Field(
        ..., min_length=1, max_length=5000, description="Feedback text"
    )
    context: FeedbackContext = Field(..., description="The view the report comes from")

    @field_validator("context")
    @classmethod
    def context_size_limit(cls, v: FeedbackContext) -> FeedbackContext:
        """Reject a context larger than 100 KB as JSON."""
        if len(v.model_dump_json().encode("utf-8")) > FEEDBACK_CONTEXT_MAX_BYTES:
            raise ValueError("Kontekst zgłoszenia przekracza 100 KB.")
        return v


class FeedbackResponse(BaseModel):
    """Response model for feedback submission."""

    id: int = Field(..., description="Created feedback record id")
    status: str = Field("ok", description="Submission status")


class FeedbackUpdate(BaseModel):
    """Request model for changing the read flag of a feedback submission."""

    is_read: bool = Field(
        ..., strict=True, description="Whether the submission is read"
    )


# ===================== PUBLIC SERVICE MODELS =====================


class LayerLines(BaseModel):
    """The providers' lines of one kind of the map's data (Nogat DEV §20)."""

    attribution: list[str] = Field(..., description=DATA_ATTRIBUTION)
    terms_notice: list[str] = Field(..., description=DATA_TERMS_NOTICE)


class LayerAttribution(BaseModel):
    """The lines of the providers of the service's data (Nogat DEV §20)."""

    attribution: list[str] = Field(
        ...,
        description="Every attribution line of the service's data (Nogat DEV §20), "
        "in the order of DEV-20.4: G of the GUGiK products of the instance's data "
        "with their dates, and SG for its soil groups",
    )
    terms_notice: list[str] = Field(
        ...,
        description="The terms-of-use lines of the same data (Nogat DEV-20.7), after "
        "`attribution`",
    )
    layers: dict[str, LayerLines] = Field(
        ...,
        description="The lines of each kind of data of the map's layers, for the "
        "strip of the view while a layer of the kind is shown: `elevation` (the NMT "
        "layer, the depressions), `drainage` (the streams and catchments of the flow "
        "analysis, the NMT burned with the BDOT10k watercourses), `topography` "
        "(BDOT10k land cover, water bodies and stream lines) and `soils` (the soil "
        "groups); empty lines for a kind the instance has no data of",
    )


class TermsInfo(LayerAttribution):
    """The regulamin of the deployment and the lines of the service's data (ADR-084).

    Nogat DEV-15.7 for the regulamin; DEV-20.5 and DEV-20.7 for the lines, which the
    welcome window of the front end shows in full on the first visit, and the strip
    of the map while a layer of the data is shown.
    """

    url: str | None = Field(
        ...,
        description="Address of the filled regulamin, `/terms.html`; null when the "
        "deployment names no operator (`[nogat.operator]` of nogat.toml), and then "
        "the interface links no „Regulamin” either",
    )
    operator_email: str | None = Field(
        ...,
        description="The operator's e-mail, named under „Zgłoś uwagę” for a reply "
        "(DEV-15.12); null without the regulamin",
    )


# ===================== ECOSYSTEM MODELS =====================


class BasemapCredit(BaseModel):
    """The credit line of a base map, as the kit's catalogue writes it."""

    text: str = Field(..., description="The line shown at the foot of the map")
    links: list[tuple[str, str]] = Field(
        ...,
        description="The words of `text` that link, each with its address: "
        "`[word, address]`; empty for an own base map of the deployment",
    )


class Basemap(BaseModel):
    """A base map the map offers (Nogat DEV-15.15, ADR-089).

    An entry of the kit's catalogue `nogat-basemaps.json` the deployment allows, or
    one of its own base maps (`basemap_extra`), which has no `minzoom`, `maxzoom`,
    `bounds` or `blocks`.
    """

    id: str = Field(..., description="Id of the base map, unique on the page")
    label: str = Field(..., description="Name in the base map menu")
    kind: Literal["vector", "raster"] = Field(
        ..., description="`vector`: OpenMapTiles vector tiles; `raster`: image tiles"
    )
    url: str = Field(
        ...,
        description="The tiles: a TileJSON address for `vector`, a tile template "
        "with `{z}/{x}/{y}` or `{bbox-epsg-3857}` for `raster`; the deployment's "
        "copy when `basemap_mirrors` names one",
    )
    origin: str = Field(
        ..., description="Origin of `url`, which the deployment's CSP must allow"
    )
    minzoom: int | None = Field(None, description="Lowest zoom of the tiles")
    maxzoom: int | None = Field(None, description="Highest zoom of the tiles")
    bounds: list[float] | None = Field(
        None,
        description="Area of the tiles, `[west, south, east, north]` in degrees",
    )
    grey: bool = Field(..., description="Whether the base map is grey")
    default: bool = Field(
        ..., description="Whether the page shows it before the user chooses one"
    )
    credit: BasemapCredit = Field(..., description="Credit line of its data")
    blocks: list[str] | None = Field(
        None,
        description="The blocks of the regulamin its data needs (`osm`, `gugik`)",
    )


# ===================== COMMAND MODELS (ADR-091) =====================


class ScenariosResponse(BaseModel):
    """What ``hydrograph generate`` accepts: its duration, methods and limits."""

    max_duration_min: float = Field(
        ..., description="Longest duration of a design storm [min] (72 h)"
    )
    tc_methods: list[str] = Field(
        ..., description="Methods of the time of concentration"
    )
    hyetograph_types: list[str] = Field(
        ..., description="Hyetographs of a design storm"
    )
    uh_models: list[str] = Field(..., description="Unit hydrograph models")
    snyder_defaults: dict[str, float] = Field(
        ..., description="Snyder's coefficients Ct and Cp when the request gives none"
    )
    nash_estimation_methods: list[str] = Field(
        ..., description="Estimations of Nash's n and K"
    )
    amc: list[str] = Field(..., description="Antecedent moisture conditions")
    custom_precipitation_max_steps: int = Field(
        ..., description="Most steps of an own rainfall series"
    )
    area_limit_km2: float = Field(
        ..., description="Largest catchment of a hydrograph (SCS-CN) [km2]"
    )


class LayerAvailability(BaseModel):
    """Which optional layers of the map hold data on this server."""

    sewer: bool = Field(
        ...,
        description="The operator offers the sewer network to others and it holds "
        "at least one row",
    )


class LayerThresholds(BaseModel):
    """The flow accumulation thresholds of the precomputed networks [m2]."""

    streams: list[int] = Field(
        ..., description="Thresholds of the stream network [m2], smallest first"
    )
    catchments: list[int] = Field(
        ...,
        description="Thresholds of the sub-catchments [m2], smallest first: the "
        "values of `threshold_m2` of a precomputed delineation",
    )


class TiledLayer(BaseModel):
    """A layer of the map that is a collection of ``/ogcapi/``."""

    collection: str = Field(..., description="Its id in `/ogcapi/collections`")
    min_zoom: int = Field(..., description="The first matrix with tiles")
    max_zoom: int = Field(..., description="The last matrix with tiles")


class StreamsLayer(BaseModel):
    """The stream network, a collection of tiles for each threshold."""

    collections: dict[str, str] = Field(
        ..., description="The collection's id by the least drained area [m2]"
    )
    bounds: list[float] | None = Field(
        None, description="West, south, east and north, WGS84 degrees"
    )
    min_zoom: int = Field(..., description="The first matrix with tiles")
    max_zoom: int = Field(..., description="The last matrix with tiles")
    threshold_min_zoom: dict[str, int] = Field(
        ..., description="By threshold, the first matrix worth asking; may be empty"
    )


class RasterLayer(BaseModel):
    """What the pipeline tells of a layer it drew."""

    bounds: list[float] = Field(
        ..., description="West, south, east and north, WGS84 degrees"
    )
    generated_at: str | None = Field(None, description="When it was drawn (RFC 3339)")


class TerrainLayer(RasterLayer):
    """The terrain in colours, as tiles, as one image or as both."""

    color_min_m: float = Field(..., description="Height of the first colour [m a.s.l.]")
    color_max_m: float = Field(..., description="Height of the last colour [m a.s.l.]")
    elevation_min_m: float = Field(..., description="Lowest height [m a.s.l.]")
    elevation_max_m: float = Field(..., description="Highest height [m a.s.l.]")
    vertical_crs: str | None = Field(
        None, description="The system of the heights; absent when unknown"
    )
    image: bool = Field(..., description="Whether `layers image` has it")
    collection: str | None = Field(
        None, description="Its id in `/ogcapi/collections`; absent without tiles"
    )
    min_zoom: int | None = Field(None, description="The first matrix with tiles")
    max_zoom: int | None = Field(None, description="The last matrix with tiles")


class FileLayer(BaseModel):
    """A layer that ``layers export`` gives."""


class MapLayers(BaseModel):
    """The layers of the map; one the instance does not have is absent."""

    streams: StreamsLayer | None = None
    land_cover: TiledLayer | None = None
    terrain: TerrainLayer | None = None
    depressions: RasterLayer | None = Field(None, description="See `layers image`")
    lakes: FileLayer | None = Field(None, description="See `layers export`")
    bdot_streams: FileLayer | None = Field(None, description="See `layers export`")
    soils: FileLayer | None = Field(None, description="See `layers export`")
    sewer: TiledLayer | None = Field(
        None, description="Only where the operator offers the network to others"
    )


class LayerImageQuery(BaseModel):
    """The options of ``layers image``, in the query of its GET route."""

    layer: Literal["terrain", "depressions"] = Field(..., description="The layer")


class LayerImage(BaseModel):
    """A layer of the map that is one image."""

    layer: str = Field(..., description="The layer asked for")
    media_type: Literal["image/png"]
    bounds: list[float] = Field(
        ..., description="West, south, east and north of the image, WGS84 degrees"
    )
    data_base64: str = Field(..., description="The PNG file in base64")
    attribution: list[str] = Field(
        ..., description="Source lines of its data, to show (Nogat DEV-20.1)"
    )
    terms_notice: list[str] = Field(
        ..., description="Texts a provider requires in full (DEV-20.6)"
    )


class LayerExportQuery(BaseModel):
    """The options of ``layers export``, in the query of its GET route."""

    layer: Literal["lakes", "bdot_streams", "soils"] = Field(
        ..., description="The layer"
    )


class LayerGeoJson(BaseModel):
    """The features of a layer of the map."""

    layer: str = Field(..., description="The layer asked for")
    geojson: dict[str, Any] = Field(
        ..., description="A GeoJSON FeatureCollection, WGS84"
    )
    attribution: list[str] = Field(
        ..., description="Source lines of its data, to show (Nogat DEV-20.1)"
    )
    terms_notice: list[str] = Field(
        ..., description="Texts a provider requires in full (DEV-20.6)"
    )


class InstanceArea(BaseModel):
    """The area the data of an instance cover."""

    name: str | None = Field(..., description="Its name, given by the operator")
    area_km2: float | None = Field(..., description="Its area [km2]")
    boundary: str | None = Field(None, description="The name of its boundary file")


class InstanceDescription(BaseModel):
    """What the data of an instance cover and were made from."""

    area: InstanceArea
    counties: list[str] | None = Field(
        ..., description="TERYT codes of the BDOT10k packages; null when unknown"
    )
    nmt: dict[str, Any] = Field(
        ...,
        description="`resolution_m` of the NMT, the `segment` of its store and "
        "`vertical_crs`, the system of its heights",
    )
    hsg: dict[str, Any] | None = Field(
        ..., description="`depth_rule` of the soil groups and the `segment`"
    )
    set: dict[str, Any] | None = Field(
        ...,
        description="`project`, `name` and `closed_at` of the set of data; null for "
        "data downloaded by area",
    )
    sources: dict[str, Any] | None = Field(
        ...,
        description="Per product (`NMT`, `BDOT10k`, `SoilGrids`) the years its data "
        "were `created` and the days its files were `acquired`",
    )
    generated_at: str = Field(..., description="When it was written (RFC 3339)")


class DataProducer(BaseModel):
    """The program that gives the data."""

    tool: str = Field(..., description="`hydrograf`")
    version: str = Field(..., description="Its version")


class DataInput(BaseModel):
    """A file a loaded set was made from; what is not known is null (DAT-7.1)."""

    loaded_set: Literal[
        "streams", "bdot_streams", "land_cover", "soil_hsg", "depressions", "sewers"
    ] = Field(
        ...,
        description="The data made from it: `streams` with the sub-catchments, the "
        "BDOT10k lines, the land cover, the soil groups, the depressions or the "
        "sewers. All other members null: loaded before the origin was recorded",
    )
    provider: str | None = Field(
        ..., description="The provider's id, `GUGIK`; null for the operator's own file"
    )
    dataset: str | None = Field(..., description="The key of the dataset")
    version: str | None = Field(
        ...,
        description="Its version in the Kartograf store, a directory below the root",
    )
    area_code: str | None = Field(
        ..., description="The sheet or the county of the file, as its provider names it"
    )
    sha256: str | None = Field(..., description="The SHA-256 of the file")
    loaded_at: str | None = Field(..., description="When it was loaded (RFC 3339, UTC)")
    run_id: str | None = Field(
        ..., description="The run that loaded it, one id for all that a run loads"
    )


class DataProvenance(BaseModel):
    """Who gives the data and what they were made from (Nogat DAT-7.1)."""

    producer: DataProducer
    inputs: list[DataInput] = Field(..., description="The files, set by set")


class DataProvenanceList(BaseModel):
    """The files the data of an instance were made from."""

    provenance: DataProvenance


class DepressionsQuery(BaseModel):
    """The options of ``depressions list``, in the query of its GET route."""

    # An unknown filter is refused: passed over, it would give every depression
    model_config = ConfigDict(extra="forbid")

    min_volume_m3: float = Field(0, ge=0, description="Minimum volume [m3]")
    max_volume_m3: float = Field(1e9, ge=0, description="Maximum volume [m3]")
    min_area_m2: float = Field(100, ge=0, description="Minimum area [m2]")
    max_area_m2: float = Field(1e9, ge=0, description="Maximum area [m2]")
    bbox: str | None = Field(
        None,
        description="Bounding box 'minlon,minlat,maxlon,maxlat' (WGS84)",
        examples=["16.9,52.3,17.4,52.6"],
    )


class DepressionsResponse(BaseModel):
    """Terrain depressions as a GeoJSON FeatureCollection (WGS84)."""

    type: Literal["FeatureCollection"] = Field(..., description="GeoJSON type")
    features: list[dict[str, Any]] = Field(
        ...,
        description="At most 500 polygons, the largest volume first, each with "
        "`id`, `volume_m3`, `area_m2`, `max_depth_m` and `mean_depth_m`",
    )


class CommandsSchemaQuery(BaseModel):
    """The options of ``commands schema``, in the query of its GET route."""

    command: str | None = Field(
        None,
        pattern=r"^[a-z][a-z0-9-]* [a-z][a-z0-9-]*$",
        description="The command to describe, `<group> <verb>`; every command "
        "without it",
        examples=["watershed delineate"],
    )
