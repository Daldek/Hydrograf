# Plan: a network of subcatchments, reaches and junctions delineated at control points

Approved: 2026-11-10 (the author's decisions B1 to B7 of 2026-11-10, recorded below; the
technical details by delegation, decided here with their reasons).

Requirements: the author's decisions B1–B7; Nogat plan
`docs/plans/2026-11-10-node-provenance-in-handoff.md` (`e133635`: the origin of each node in
`nogat-handoff/1`, whose D7 leaves the origin parameters to this plan); Hydrolog plan
`docs/plans/2026-11-10-network-wizard.md` (`5b115fa`: Sieć opens a network hand-off laid out,
A6); [ADR-021](../DECISIONS.md#adr-021-graf-zlewni-czastkowych-zamiast-rastrowych-operacji-runtime), [ADR-046](../DECISIONS.md#adr-046-upstream_area_km2-jako-kryterium-wyboru-galezi-w-trace_main_channel), [ADR-050](../DECISIONS.md#adr-050-unified-delineate-watershed-endpoint), [ADR-054](../DECISIONS.md#adr-054-baza-odniesienia-dla-hydraulic_length_km--outlet_flow_dist_m), [ADR-068](../decisions/0068-handoff-to-hydrolog-built-by-the-api.md), [ADR-069](../decisions/0069-pmaxtp-watershed-mean-by-thiessen-polygons.md), [ADR-070](../decisions/0070-flow-path-heads-measured-in-preprocessing.md); decision [ADR-080](../decisions/0080-network-delineation-at-control-points.md). Scope:
the new `POST /api/delineate-network`, its core modules, the hand-off of a network and the
map mode „Sieć zlewni”; the cell measures of `scripts/export_catchment_parameters.py` move
into `core/`. Not in scope: routing and the cross-sections of the reaches (Hydrolog's, B4), a
hydrograph of the network or of one of its elements in Hydrograf, Nash by Lutz in the network
document (Hydrolog's A5). Five stages, each on its own branch (Stages).

## Goal

The person clicks the closing section A on a river and control points above it (tributaries at
their mouths, gauges), sees on the map the network Hydrograf builds (subcatchments, reaches,
junctions) with the parameters of each element, and copies it to Hydrolog's „Sieć i
trasowanie” as one hand-off that opens there laid out, with the origin of every node.

## The author's decisions (2026-11-10)

1. **B1.** The person clicks the closing section A and any points on tributaries (and points
   inside, such as gauges). The flow paths from the points to A form a tree; junctions are where
   the paths merge, at confluences.
2. **B2.** The elements of HEC-HMS: each tributary gets its catchment to its mouth; the main
   river above the first junction is a headwater subcatchment; each reach of the main river
   between junctions is a reach; each reach has its intermediate catchment (przyrzecze), the
   area draining to it without the catchments of the clicked points, entering the junction
   below it unrouted.
3. **B3.** A point inside a unit (not at its boundary) is split by the raster at once (pyflwdir
   basins of several outlets in a window); confluences are unit boundaries of the catchment
   graph and need no raster.
4. **B4.** Each subcatchment and przyrzecze gets the parameters of a delineation (area, CN, land
   cover, soil groups, morphometry, PMAXTP); the longest flow path of a przyrzecze is computed
   within it (it is closed downstream). A reach gets its length as the difference of the flow
   distances to the outlet of its ends (`CatchmentGraph._outlet_flow_dist_m`, D8 along the
   burned BDOT10k/MPHP lines) and its slope from the NMT elevations of its ends; the length of
   the vector line (MPHP/BDOT10k), where there is one, as a check. The cross-section (Manning's
   n, width) is left to Hydrolog.
5. **B5.** The areas of the elements sum to the area of A's catchment.
6. **B6.** `POST /api/delineate-network` (a list of points with ids), a map mode to place the
   points and see the tree, and the hand-off: one `nogat-handoff/1` with one
   `hydrolog-network/1` holding the whole network (subcatchments, reaches with length and
   slope, junctions, outlet).
7. **B7.** The origin of each node in the hand-off needs an additive change of Nogat first
   (producers before consumers): the Nogat plan above.

The order of the work: Nogat (the origin of each node) → Hydrolog's library (A5, A4) →
Hydrograf (this plan) and Hydrolog's GUI (A1–A3, A6).

## Where it starts (`develop` `b33594d`)

| Fact | Consequence |
|---|---|
| The catchment graph holds one sub-catchment per stream segment and threshold, each draining into one below ([ADR-021](../DECISIONS.md#adr-021-graf-zlewni-czastkowych-zamiast-rastrowych-operacji-runtime)); a segment ends at every confluence and change of Strahler order (`core/stream_extraction.py::vectorize_streams`), so it drains into the head cell of the segment below | every confluence of a network is a boundary of its sub-catchments: a junction needs no raster (B3) |
| The precise mode takes the cells draining to the clicked cell in a window of the saved rasters (`core/raster_service.py`, pyflwdir, at most `MAX_WINDOW_CELLS` = 40 M) and its statistics from the graph for the whole sub-catchment of the click ([ADR-054](../DECISIONS.md#adr-054-baza-odniesienia-dla-hydraulic_length_km--outlet_flow_dist_m), Consequences) | the sub-catchment of a point would be counted in two elements |
| `scripts/export_catchment_parameters.py` measures the panel's parameters from the cells of a polygon on the saved rasters; `test_a_delineated_watershed_gets_the_values_of_the_panel` finds them equal to `_build_watershed_response` for every whole-unit watershed of a synthetic `process_dem` run | measured from its cells, an element gets the parameters of a delineation (B4), the parts of split units included |
| `trace_main_channel` goes up at each confluence into the branch of the largest `upstream_area_km2` ([ADR-046](../DECISIONS.md#adr-046-upstream_area_km2-jako-kryterium-wyboru-galezi-w-trace_main_channel)) | the main river of any point is defined without river names |
| `outlet_flow_dist_m` of a sub-catchment is the flow distance at the cell below its outlet, the head cell of the one below ([ADR-054](../DECISIONS.md#adr-054-baza-odniesienia-dla-hydraulic_length_km--outlet_flow_dist_m)), from `04b_stream_distance` | the flow distance at a junction is in the graph, at a point in the same raster |
| `hydrolog-network/1` (Hydrolog `759d7ef`, pinned): subcatchment (`watershed`, `runoff`, optional `rainfall`), reach (`muskingum-cunge` requires `length_km` and `slope_m_per_m`, the section is optional), junction (`from` of one or more), outlet (`from` of exactly one), ids `^\w[\w.-]*$` up to 64 characters; `description` (up to 500 characters) and `position` came later (`46c743f`, in `develop` `055a433`) | the whole network fits; a node's `description` needs a pin at `46c743f` or later |
| `runoff {"model": "curve-number"}` is SCS with Kirpich's tc by default (the schema), which needs `cn`, `flow_path_length_km` and `flow_path_slope_m_per_m` | each subcatchment carries them where they can be measured |
| `nogat-handoff/1` gains the optional `node_provenance`, `{node id: {input: origin}}`, an entry winning over `provenance` (Nogat plan, D1–D4) | the origins below |
| Sieć opens a network hand-off without rainfall or positions, laid out from its structure (Hydrolog plan, D4, D7–D9); `route network` needs each reach's section from the person (Nogat plan, its example) | the hand-off carries neither |
| Production runs the API with 2 workers in 8 GB (`docker-compose.prod.yml`, `docker-compose.yml`); nginx gives `/api/` 120 s (`proxy_read_timeout`), Cloudflare's proxy gives up after 100 s | a budget per request and one network at a time per worker |
| Production's rasters: 7,194 × 8,143 cells of 5 m (58.6 M); six of them over a window of 24.0 M cells read in 3.2 s at 22 bytes a cell (measured, Performance) | the window of a whole network is affordable |

## Terms

- **Unit:** a sub-catchment of the graph at `DEFAULT_THRESHOLD_M2` (10,000 m², 1 ha): the cells
  draining to one stream segment, from its head cell (a confluence or a channel head) to its
  outlet cell, which drains into the head cell of the unit below.
- **Control point:** A or a point of the request, after snapping (D2, D3).
- **Trunk of a control point p:** its main river, from p's cell up its unit's segment, then up
  the units `trace_main_channel(u_p, …)` chooses ([ADR-046](../DECISIONS.md#adr-046-upstream_area_km2-jako-kryterium-wyboru-galezi-w-trace_main_channel)).
- **Element:** a subcatchment (headwater or tributary) or a przyrzecze: the cells draining to
  one outlet cell (D5).
- **fd:** the flow distance to the outlet of the grid, `04b_stream_distance` [m].

## Decisions

### D1. Units of 1 ha; the points snap to the network drawn on the map

The elements are made of units. The request names the stream network the points snap to,
`threshold_m2`: the threshold of the map's streams (`Hydrograf.map.getStreamsThreshold()`), at
least 10,000 m². Why: a confluence of a coarser network is a confluence of the 1 ha network, so
every junction is a unit boundary whatever the map shows (B3); the precise mode measures at
1 ha too, so the elements get its parameters (B4); the person clicks the rivers drawn on the
map, not the 1 ha gullies beside them.

### D2. A point snaps to the nearest stream cell

Each point, A included, moves to the centre of the nearest cell within `NETWORK_SNAP_M` = 100 m
whose accumulation (`04_flowacc`, in cells) reaches `threshold_m2`, the larger accumulation on
a tie; read in a window of 100 m around the click. None → `network_point_off_stream` (404). A
stream cell of `threshold_m2` is a stream cell of 1 ha and carries its own segment's label in
`10_subcatchments_10000`, so its unit is that label and its fd the raster's value there. Why: a
click beside the channel would delineate a few cells of hillside, as the precise mode does with
the clicked cell; the largest accumulation within the radius (StreamStats' rule) would move a
point at a tributary's mouth onto the main river. The map shows each point where it snapped,
and a point on the wrong branch is dragged off it.

### D3. A point at a tributary's mouth delineates the tributary to its mouth

A point that lies off its parent's trunk (D4) and at most `MOUTH_TOLERANCE_M` = 50 m along the
flow above its junction moves to the outlet cell of the last unit above the junction on its
branch: its subcatchment (or its own junction, when points lie above it) enters the junction
directly, with no reach between (B2: „each tributary gets its catchment to its mouth”). Why: a
click at a mouth lands some cells above the confluence, and each tributary would bring a reach
of a few metres and a przyrzecze of a few cells; 50 m is the accuracy of a click at the zoom
the rivers are drawn at. The point moved is a unit boundary, so it needs no raster (B3); the
response marks it (`at_mouth`). ~~A point on a trunk keeps its place: a gauge a few metres above
a junction gets a short reach.~~

*Amended 2026-11-11 (the coordinator, after S5):* the rule applies wherever the paths of two
control points merge, at every junction, not only where a point enters its parent's trunk. A
point at most 50 m along the flow above a junction where its path meets another branch of the
network moves to the outlet cell of the last unit above that junction on its own branch, and
enters it directly: a point off its parent's trunk takes the lowest such junction on its way to
the trunk (its junction on the trunk, as above, or a confluence where its path merges with the
path of another point of the same parent, S2's decision 1); a point on its parent's trunk (a
gauge) the first confluence below it where the path of a point enters the trunk. Two points
moved to one cell are refused (`network_points_coincide`, test 6). A point whose path runs down
its parent's trunk into the parent with no such confluence between (two points within 50 m on
one river) keeps its place and its reach, which carries the parent's own cells (D5). Why: S5's
network 2 had a reach of 34 m and a przyrzecze of 0.0004 km² where a point 34 m above the mouth
of its tributary met the path of a gauge on the Kaczawa, off A's trunk; a gauge clicked a few
metres above a confluence gave the same.

*Amended 2026-11-11 again (the coordinator, after the author's report on kaczawa2: A at the
confluence of the Nysa Szalona and the Kaczawa, P1 7.1 m above A on the Nysa Szalona, gave a
reach of 7.1 m whose przyrzecze held the whole Kaczawa):* a point at most 50 m above a node whose
cell is a confluence of the network (A, a control point with points above it, any junction)
moves to the outlet cell of the last unit above that confluence on its own branch (`at_mouth`)
and enters the node directly, as a tributary does, also when no other point's path enters
there: no reach is made. A control point's cell is such a confluence when a branch of points or
a river of the request's network (D5, amended) joins its trunk there; a gauge on the trunk then
takes the parent's cell as a junction of the mouth rule. Two points within 50 m on one river,
with no such confluence at the lower one, keep their places and the reach (D5).

*Amended 2026-11-11 by plan [`2026-11-11-network-nodes.md`](2026-11-11-network-nodes.md), N2 and
N3 (the author, after his kaczawa2 network with P1 7 m above A at a confluence):* this decision
and its two amendments are superseded. A node of the network is a stream cell of `threshold_m2`
into which two or more streams of `threshold_m2` drain. After D2 every control point, the closing
section included, moves to the nearest node along the stream within `MOUTH_TOLERANCE_M` (50 m of
flow distance): the first node below it, or the head cell of its own unit when that cell is a
node above it; on both the nearer, on a tie the lower. A point drawn to a node is that node (a
`J`), any node counts with or without other points, and the response's `at_mouth` is `at_node`.

### D4. The tree: each control point's trunk takes the junctions of the points above it

1. The parent of a point is the first control point on its flow path downstream: the nearest
   below it in its own unit (by fd), else the uppermost in the first unit below that holds one;
   A at the latest. A point whose path does not reach A → `network_point_outside` (400).
2. A point q whose parent is p joins p's trunk where its path first meets it: at q itself when
   q's unit is on the trunk (a gauge on the main river), else at the head cell of the trunk unit
   its path enters, a confluence: the junction J(q).
3. The nodes of p's trunk are the junctions and points it carries, ordered by fd. Its edges run
   between consecutive nodes and from the lowest node to p; a point off the trunk and more than
   50 m above its junction adds the edge from it to its junction, along its branch.
4. Every edge is a reach with its przyrzecze. The trunk above its uppermost node, when that node
   is a junction, is a headwater subcatchment. A point with no point above it is a
   subcatchment: a tributary when it lies off its parent's trunk, the headwater when on it.
5. Every junction and every control point with points above it is a junction of the network;
   A's junction flows into the outlet (`OUT`).

Why: B2 makes the main river above the first junction a headwater, and the paths of the points
alone carry no main river: with points at tributary mouths the first merge of two paths lies on
the main river below both, and the headwater, often most of the area, would fall into the
przyrzecze of the first reach and enter its junction unrouted. The main river of each control
point by the rule of the delineation ([ADR-046](../DECISIONS.md#adr-046-upstream_area_km2-jako-kryterium-wyboru-galezi-w-trace_main_channel)) gives HEC-HMS's layout for points at tributary
mouths and the same layout nested for points above points (a gauge on a tributary with points
on its own tributaries). Every confluence as a junction would make hundreds of elements at
1 ha. [ADR-080](../decisions/0080-network-delineation-at-control-points.md), option 1.

*Amended 2026-11-11 (the coordinator, after the author's report on kaczawa2):* the points q whose
paths enter p's trunk through one unit u (a branch without a point at its mouth) form a branch
whose trunk is the main river from u up (`trace_main_channel`, as for a control point): each
joins it as in 2 (at itself, at most one of them, or at the confluence where its path enters it),
its nodes and edges are as in 3 and 4, its lowest node enters J(q) by an edge through u (or at
its mouth, D3), and the points whose paths enter it through one unit form a branch of the branch
in the same way. The junctions of the mouth rule (D3) include these confluences. S2's decision 1
(the points of a branch meet only where their paths merge) is superseded: it is option A of
[ADR-080](../decisions/0080-network-delineation-at-control-points.md)'s decision 1 inside a branch, and with points on the tributaries of a branch the main
river of the branch above the uppermost of them fell into the przyrzecze of the first reach
(Results, after the author's report). Now every reach runs down a main river: a river that joins
it inside its przyrzecze drains no more than the river the reach brings to that confluence
(`tests/unit/test_network_tree.py` checks it on every network it builds).

*Amended 2026-11-11 by plan [`2026-11-11-network-nodes.md`](2026-11-11-network-nodes.md), N4:* every control point is a node of
the tree, whether points lie above it or not. A point not at a node (`P<n>`) splits its river: the
element above it (a headwater, or the reach from the next node up with its przyrzecze) enters it,
and it enters the next node down by a reach with its przyrzecze. A point at a node (`J<n>`) is
that confluence: every branch that joins there enters it, the main river first; a branch without
a point is a headwater with no reach, a branch with points enters through its lowest node and a
reach. 2 and the trunk of a branch stand (its junction is a `J` the network makes); 4's tributary
is gone (N7); 5's outlet is `O` (N1). The closing section alone is a network (`points` may be
empty): at a node one headwater per branch into its `J`, elsewhere one headwater into its `P`.

### D5. The cells of each element

Every element ends at one outlet cell and holds the cells whose first element outlet downstream
(the cell itself included) is it:

- a control point's cell ends the element that reaches it along its trunk: its own subcatchment
  when no point lies above it, else the przyrzecze of its trunk's lowest edge, or the headwater
  when no node lies on the trunk above it;
- a junction ends each element that reaches it on a branch (the headwater, the przyrzecze of an
  edge from above, a tributary at its mouth) at the outlet cell of that branch's unit above it;
- the junction's own cell, the cells draining into it from the side and the units that join
  there without a point belong to the element below the junction (the przyrzecze of its edge
  downward), as they belong to the unit below in the graph; the part of A's unit below A lies
  outside the network.

In the graph a unit belongs to the element of the first element outlet on its segment from its
head, else to the element its unit below receives at its head: one pass over the units of A's
catchment from A upward (`CatchmentGraph.upstream_tree`, new: the order of
`traverse_upstream` and the unit below each). An element without cells (an edge between two
neighbouring cells) is left out. Why: these are the boundaries the units have, except at
control points; every cell of A's catchment gets one element; no element is open downstream,
so the flow paths of a przyrzecze stay inside it (B4).

*Amended 2026-11-11 (the coordinator, after the author's report on kaczawa2, with D3):* a
river of the request's network, a unit whose upstream area reaches `threshold_m2`, that joins
at the cell of a junction (a confluence, or a control point with points above it at the head of
its unit) beside the trunk and the branches of points is a subcatchment of its own (kind
`headwater`, no point; „Dopływ do przekroju A” at A's junction, „Dopływ powyżej J…” at another)
that ends at the outlet cell of that unit and enters the junction, not a part of the przyrzecze
of the edge into a control point's cell or of the edge below a confluence. A smaller stream
stays where the bullets above put it. When a control point's trunk enters it at its mouth (D3),
no przyrzecze ends at its cell: its own cells (the cell, those draining into it from the side and
the smaller streams joining there) go to the largest branch beside the trunk that ends in a
river or in the przyrzecze of an edge, which then ends at the point's cell (a przyrzecze names
the point, a river does not); without one they are an element of their own, a headwater without
a point that enters the junction. Every reach still runs down a main river, and no przyrzecze
holds a river that joins at a junction (`tests/unit/test_network_tree.py` checks both on every
network it builds).

*Amended 2026-11-11 by plan [`2026-11-11-network-nodes.md`](2026-11-11-network-nodes.md), N5 (the author's variant 1):* a point
at a node takes the place of the confluence junction: each branch's element ends at the outlet
cell of its unit above the node, and the node's own cell and the cells that drain into it from
the side belong to the element below it (the przyrzecze of its reach down); no unit is split by a
point at a node (D6 applies only to a point inside a unit). For the closing section at a node the
network ends at those outlets, and its own cell and side cells lie outside it. The amendment
above that gives a control point's own cells to the largest branch beside the trunk is
superseded. A river without a point that joins a reach between its ends stays in the przyrzecze.

### D6. A unit with a control point inside is split by pyflwdir (B3)

A unit that holds a control point not at its outlet cell is split in the window of D7:
`pyflwdir` `basins` on the D8 of the unit's extent plus one cell (`d8_from_saved_flowdir`), with
an outlet at each control point in it and at its outlet cell; each cell of the unit takes the
element of the first outlet below it (checked: two outlets on a line of five cells give
`[1 1 2 2 2]`). Two or more points in one unit split it into three or more parts in the same
pass, so points on the same unit are no error; points that snap to one cell are
(`network_points_coincide`). Why: B3; one pass for any number of points; the other cells of the
window keep their units.

### D7. One window of the saved rasters over A's catchment

The units of A's catchment (`traverse_upstream` from A's unit) give the window: their extent
(`catchments_bounds`) and 50 m (`WINDOW_MARGIN_M`), grown as the precise mode grows its window
while a cell of these units lies on an edge that is not the edge of the rasters. It holds the six
rasters the measures read (`02_filled`, `05_slope`, `04_flowacc`, `03_flowdir`,
`04b_stream_distance`, `10_subcatchments_10000`, resolved through `Settings`, the active unit
run's mosaics first) and the element raster (int16), built from the labels by a table unit →
element and overwritten by D6 for the split units. A window of more than
`NETWORK_MAX_WINDOW_CELLS` = 60 M cells is refused before it is read
(`network_window_too_large`, 422). Why: 22 bytes a cell (measured) and 2 for the element raster
make about 1.4 GB at the cap, the precise mode's budget at its 40 M cells of 35 bytes; 60 M take
production's whole grid (58.6 M); pyflwdir runs only on the split units, and no flow directions
are computed: the rasters are the pipeline's, as for the precise mode and the flow paths.

*Amended 2026-11-11 (the coordinator, after S5, which measured 2.30 GB for the whole grid):*
the window holds the slope only while the terrain statistics of all elements are taken (one
`zonal_summary`) and the labels only until the element raster holds them; the main channels
take their labels from the labels of the stream cells of the units, kept apart (about 1 M cells
of the whole grid). Each element is measured in its frame of views of the window, and no
measure copies a frame or takes a mask per candidate cell. So a network holds 17 bytes a cell
(the window and the element raster), 21 while the labels or the slope are held; the budget of
the Performance section stands (Results, after S5).

### D8. Each element is measured from its cells

Stage S1 moves the measures of `scripts/export_catchment_parameters.py` (`_terrain`, `_outlet`,
`_baseline_m`, `_flow_path_columns`, `main_channel`, `_channel_columns`, the window of
`read_polygon_cells`) and `_overland_segments`, `d8_from_saved_flowdir` and
`INTERMEDIATE_SUFFIXES` of `scripts/process_dem.py` into `core/cell_parameters.py`, taking a
window of the rasters and a mask of the cells that drain to the outlet; the export (its polygon
and the pyflwdir basin of its outlet give the mask) and `process_dem` import them, no copies.
`_overland_segments` becomes a walk along the saved D8 directions from each head to the first
stream cell (numba, many heads at once), so no measure builds a pyflwdir object: an element's
bounding box can hold tens of millions of cells, and its cells drain to its outlet by D5, so it
needs no basin. The tests of the export and of `process_dem`'s flow paths guard that the walk
measures what pyflwdir's `path` measured. An element is measured with them:

- **Terrain:** `zonal_summary` over the element raster, one pass for all elements: area (cells ×
  cell area, km² to 6 decimals, exact to the cell), elevations, mean slope, the histograms of
  1 m bins the units have, normalized as `aggregate_hypsometric` does.
- **Outlet:** the element's outlet cell (D5), its elevation in the filled DEM, in WGS84.
- **Flow paths:** `watershed_flow_paths` on the element's cells, closed downstream (D5), from the
  fd of the cell below the outlet ([ADR-054](../DECISIONS.md#adr-054-baza-odniesienia-dla-hydraulic_length_km--outlet_flow_dist_m)): the longest flow path and its slope from its head,
  the divide path, the overland segment down to the first 1 ha stream cell ([ADR-070](../decisions/0070-flow-path-heads-measured-in-preprocessing.md)).
- **Main channel:** up from the outlet into the element's stream cell of the largest
  accumulation, as `trace_main_channel` goes up the element's units only; its length by D8
  steps, its slope from its source; its BDOT10k part from `stream_network.is_real_stream` of the
  units it crosses (`contiguous_real_length_km`); `length_to_centroid_km` is the centroid of the
  element's boundary projected on the channel's line (Snyder, Lutz). A przyrzecze's channel runs
  up its reach.
- **Drainage indices** (`drainage_density_km_per_km2`, `stream_frequency_per_km2`,
  `max_strahler_order`, `bdot_stream_length_km`, `bdot_stream_count`): from the graph's values
  of the element's units, a split unit's segment shared by the stream cells in each part.
- **From the boundary (D9):** perimeter and shape indices (`calculate_shape_indices`); land cover
  with the CN of the soil-cover complexes and the shares of forest and urban land, and the soil
  groups (`build_land_cover_stats`, `build_hsg_stats`, the boundary simplified 20 m above 5 km²,
  as the panel does); the PMAXTP Thiessen weights (`thiessen_cells`, [ADR-069](../decisions/0069-pmaxtp-watershed-mean-by-thiessen-polygons.md));
  `hydrograph_available` up to 250 km².

The result is a `WatershedResponse` per element, the panel's model: the front end shows an
element as it shows a watershed, and the hand-off takes its `morphometry` as [ADR-068](../decisions/0068-handoff-to-hydrolog-built-by-the-api.md) does. Why:
the export's test proves these measures equal to the panel's for whole units, and they are exact
for the parts of split units; the graph's path would need pseudo-units in every function keyed
by `segment_idx`, and a precise delineation per element would read a window each ([ADR-080](../decisions/0080-network-delineation-at-control-points.md),
option 3).

### D9. The boundaries are one coverage

The element raster is vectorized once (`rasterio.features.shapes`), its rings are noded so that
each meeting point of three elements is a vertex of every ring through it (a valid coverage),
and the elements are simplified together at 5 m (`shapely.coverage_simplify`; `uv.lock` has
shapely 2.2.0, whose GEOS 3.14 has it). A's boundary is their union. Why: the precise mode's
smoothing of each polygon alone (Chaikin) would leave gaps and overlaps along the shared edges;
the coverage keeps them shared, so the map shows the tree without slivers and no land is counted
twice. Measured: 2.3 s to vectorize and node 40 elements of 24 M cells, 0.34 s to simplify them
(148,181 to 44,775 vertices, a valid coverage).

### D10. Reaches

For the edge from node n down to node m:

- `length_km` = (fd(n) − fd(m)) / 1000 (B4): fd at a junction is `get_outlet_flow_dist_m` of the
  units draining into it, at a control point the raster at its cell; both come from
  `04b_stream_distance`, and a test checks that they agree at junctions.
- `slope_m_per_m` = (z(n) − z(m)) / (1000 · `length_km`), z the NMT (`01_dem`,
  `resolve_dem_path`) at the two cells (B4). Where it is not positive,
  `MIN_REACH_SLOPE_M_PER_M` = 0.0001 (0.1 ‰), with the origin `"slope": "minimum"` and a
  notice. Why the NMT and not the filled DEM: the filled DEM carries the 2 m of the burning and
  the strict descent of [ADR-072](../decisions/0072-stream-smoothing-follows-the-digitized-direction.md) and [ADR-077](../decisions/0077-burned-lines-flow-the-way-of-their-watercourse.md) on burned lines only, so a reach with one burned end
  gets 2 m wrong; the floor, because Hydrolog refuses a slope that is not positive and a lowland
  reach of a few cells can show none.
- `vector_length_km` (the check of B4): the reach's D8 line is sampled every 10 m; each sample
  takes the nearest line of `bdot_streams` within 25 m (`BDOT_BUFFER_M`, the matching buffer of
  [ADR-044](../DECISIONS.md#adr-044-bdot10k-stream-matching-w-preprocessingu)); the length is the sum, over consecutive samples, of the distance along their line
  when they share it, else between their projections. Null when a sample has no line within
  25 m. `vector_source` is `"bdot10k"`: the table holds BDOT10k's SWRS, SWKN and SWRM lines, the
  MPHP watercourses among them without their identifiers. Why: the BDOT10k lines split at every
  tributary, so a merged line rarely spans a reach, and the lines inside a corridor count the
  tributaries crossing it.
- The line of the reach is the centres of its D8 cells (`path_coords`).
- No section (B4); `"method": "muskingum-cunge"` in the hand-off.

*Amended 2026-11-11 (ADR-080 D10a, after the author's report on kaczawa2):* a reach shorter than
`SHORT_REACH_M` (200 m) or of the minimum slope gives the notice `reach_short_or_flat`, in the
preview too, with `move_to` (the outlet cell of the last unit above the confluence on the point's
branch) for a reach from a point into a confluence; a reach of the minimum slope is handed off as
`"method": "lag"` with `lag_min` = max(1, round(1000 · `length_km` / 0.5 / 60)) and
`method_reason` `"flat"` in `node_provenance` (D14), since Muskingum-Cunge cannot route it. The
notice `reach_slope_minimum` is replaced.

### D11. The check of B5

The cells of the elements (the element raster) must equal the cells of A's catchment counted from
the graph: the sum over the units of A's catchment of `round(area_km2 / cell area)`, less the
cells of A's unit below A. Any difference is a defect: 500 `internal_error` with the reason
`network_area_mismatch`, never a network whose areas do not add up. The response gives both
sums (`area_check`). Why: two independent counts, the preprocessing's unit areas and the
window's labels, catch a unit missing from the window and a label missing from the graph;
compared in cells, since the graph keeps `area_km2` as float32.

*Amended 2026-11-11 by plan [`2026-11-11-network-nodes.md`](2026-11-11-network-nodes.md), N5:* for the closing section at a
node the cells of the elements are compared with the sum of the cells of the branches that enter
it (the units above the node's cell): its own cell and side cells lie outside the network.

### D12. Errors

Problem documents of the registry's codes ([ADR-059](../decisions/0059-rest-errors-as-problem-json.md)); the new message IDs with English and Polish
texts in `core/messages.py`; `details` names the point (`point_id`, `point_ids`), so the map
marks it.

| Case | Status and code | Message ID (reason) |
|---|---|---|
| Invalid request: coordinates, no point, more than 30 points, an id not `^[A-Za-z0-9][A-Za-z0-9_-]{0,15}$`, two ids equal without regard to case, `threshold_m2` below 10,000 | 400 `validation_error` | `invalid_request` (pydantic, `errors[].pointer`) |
| A point (or A) with no stream cell of `threshold_m2` within 100 m, or off the rasters: „Punkt {point_id} leży dalej niż 100 m od cieku sieci {threshold}.” | 404 `not_found` | `network_point_off_stream` |
| A point that does not drain to A: „Punkt {point_id} nie odwadnia się do przekroju zamykającego {outlet_id}.” | 400 `validation_error` | `network_point_outside` |
| Points, or a point and A, on one cell after D2 and D3: „Punkty {point_ids} trafiają w tę samą komórkę cieku.” | 400 `validation_error` | `network_points_coincide` |
| The window of A's catchment above 60 M cells: „Zlewnia przekroju zamykającego jest za duża dla sieci: …” | 422 `unsupported` | `network_window_too_large` (`cells`, `max_cells`) |
| The catchment graph not loaded | 503 `store_unavailable` | `catchment_graph_unavailable`, as `delineate-watershed` |
| A raster missing, or the rasters not on one grid | 503 `store_unavailable` | `network_rasters_missing`, `raster_grids_differ` |
| Another network still running in this worker after 15 s (D13) | 503 `store_unavailable` | `network_delineation_busy` |
| The elements do not add up to A (D11) | 500 `internal_error` | `network_area_mismatch` |
| Any other failure | 500 `internal_error` | `network_delineation_failed` |

Points on the same unit are no error (D6). An element above 250 km² is no error: its
`hydrograph_available` is false and a notice names it, since SCS-CN's limit applies to each
subcatchment, not to the network.

*Amended 2026-11-11 by plan [`2026-11-11-network-nodes.md`](2026-11-11-network-nodes.md), N1, N4 and N6:* `points` may be empty
(0 to 30; the closing section alone is a network); `outlet.id` has no default `A` and is required.
The ids of the request are the client's handles: unique, of the pattern above, named in
`details` (`point_id`, `point_ids`) and never in the hand-off. Two points on one cell after N3,
in practice two drawn to one node, are refused with `network_points_coincide`: „Punkty
{point_ids} trafiają w ten sam węzeł sieci: jeden punkt w węźle już dzieli zlewnię na cieki,
które się w nim łączą. Usuń jeden z nich albo przesuń go dalej niż 50 m od węzła.”

### D13. One network at a time per worker

The endpoint runs under a lock of its process (`threading.Lock`); a second request waits up to
15 s, then gets 503 `network_delineation_busy`. With production's two workers at most two
networks run at once, about 4 GB of the 8 GB at the cap. The nginx limits of `/api/` stay (10
requests a second, burst 20): the lock and the window cap bound the cost. Why: a network reads
up to 1.4 GB of rasters, several times the precise mode's usual window, and the endpoint is
public.

### D14. The hand-off

`core/handoff.py` gains `build_network_handoff` beside `build_handoff`, with the same envelope
constants ([ADR-068](../decisions/0068-handoff-to-hydrolog-built-by-the-api.md)):

- **Envelope:** `schema`, `created_at`, `producer` (Hydrograf and its version), `subject`;
  `provenance` `{"watershed": {"source": "hydrograf", "point": "A", "latitude": …,
  "longitude": …, "threshold_m2": …}}`, A's snapped place (Nogat D4: the network's origin);
  `node_provenance` with an entry for every subcatchment, reach and junction (Nogat D7), none for
  `OUT`.
- **Payload** `hydrolog-network/1`: `name` (= `subject`), `description`, and the `nodes` in the
  order of D15. No `rainfall`, `timestep_min` or `result`, as the hand-off of
  `delineate-watershed`: the person sets the network's rainfall first, in Sieć's step „Sieć”
  (Hydrolog's A2).
- **Subcatchment:** `watershed` = `watershed_parameters(morphometry, name)` (the keys of
  `WatershedParameters`, the area to 6 decimals, so the subcatchments sum to A in Hydrolog too),
  `runoff` `{"model": "curve-number"}` (Hydrolog's defaults, as the delineation's hand-off),
  `description`.
- **Reach:** `method` `muskingum-cunge`, `from` (one node), `length_km`, `slope_m_per_m`,
  `description`; no section: the person gives Manning's n and a width in Sieć before the network
  is routed (B4).
- **Junction:** `from` (its inflows: the trunk's first, then the branches by upstream area),
  `description`. **Outlet** `OUT`: `from` A's junction.
- **Names and descriptions** (Polish, at most 500 characters, no control characters): `subject`
  is A's `name`, else `watershed_name` of A, then „, sieć” and the number of subcatchments
  („3 zlewnie”, „5 zlewni”); headwater „Zlewnia górna powyżej J1” or „… do punktu P3 (name)”;
  tributary „Dopływ do punktu P1 (name)”, at its mouth „Dopływ do ujścia przy P1 (name)”;
  przyrzecze „Przyrzecze odcinka R1”, each with its area; reach „Odcinek od J1 do J2: 5,07 km,
  spadek 0,98 ‰ (NMT)” or „(minimalny)”; junction „Zbieg: dopływ P1 (name)”, „Punkt P3 (name)” or
  „Przekrój zamykający A (name)”.
- **The origin parameters** (Nogat D7 leaves them here), `source` `"hydrograf"` in each:
  - subcatchment, input `watershed`: `element` (`"headwater"`, `"tributary"`,
    `"intermediate"`), `point` (the request's id of the point it ends at, if any), `reach` (of a
    przyrzecze), `at_mouth` (true when D3 moved its point), `latitude`, `longitude` (its outlet);
  - reach, input `node`: `element` `"reach"`, `length` `"flow_distance"`, `slope` `"nmt"` or
    `"minimum"`, `upstream_elevation_m`, `downstream_elevation_m` (the NMT at its ends),
    `vector_length_km` and `vector_source` `"bdot10k"` when there is a check length;
  - junction, input `node`: `element` (`"confluence"`, `"point"`, `"outlet"` for A's), `point`
    (its point's id, if any), `latitude`, `longitude`.
- **Copies and pins:** S3 copies Nogat's envelope of its step 1 into
  `schemas/nogat/handoff-1.schema.json`, its commit and SHA-256 in `schemas/nogat/README.md` and
  the [CHANGELOG](../CHANGELOG.md) (as for `8727f6e`), and pins Hydrolog at the commit of Nogat's release set then
  current, at `46c743f` or later (the schema with `description`; after Hydrolog's library stages
  W1 and W2, HUB-5.2).

No `position`: Sieć lays a network without positions out from its structure (Hydrolog plan, D7,
D8). The single-watershed hand-offs of `delineate-watershed` and `generate-hydrograph` do not
change (Nogat D7).

*Amended 2026-11-11 ([ADR-080](../decisions/0080-network-delineation-at-control-points.md) amended: two kinds of subcatchment for the person; D10a):* a
headwater is named as a tributary, „Dopływ do punktu P3 (name)”, „Dopływ do ujścia przy P3
(name)”, without a point „Dopływ powyżej J1” and at A's junction „Dopływ do przekroju A (name)”;
a confluence names the point at the top of its trunk, whose subcatchment the trunk brings directly
or by its reach, before the points of its side branches („Zbieg: dopływ P1, dopływ P2”); a reach
of the minimum slope is a `lag` (D10). The `element` `"headwater"` of `node_provenance` stays.

*Amended 2026-11-11 by plan [`2026-11-11-network-nodes.md`](2026-11-11-network-nodes.md), N1 and N7:* the kind `tributary`
goes: every point is a node, so a subcatchment is a `headwater` („Dopływ”) or an `intermediate`
(„Przyrzecze”). The outlet is `O` (was `OUT`), `from` the closing section's node, and
`provenance.watershed.point` is that node's id (`J1` or `P1`); no id of the request reaches the
hand-off. Names: „Dopływ do J4 (ciek główny)” for the main river's headwater into a node,
„Dopływ do J4” for another branch, „Dopływ do P3” above a `P`, by the node's id only (the name of
the node's point is the node's own description), „Przyrzecze
odcinka R4”; a node „Zbieg: Paszówka” (a point drawn to a confluence; „Zbieg” without a name or
made by the network), „Punkt: Nysa Mała” (a `P`), „Przekrój zamykający: Kaczawa” (the closing
section, at a node or not; „Punkt”, „Przekrój zamykający” without a name). In `node_provenance` a
subcatchment has `element` `"headwater"` or `"intermediate"` and `point` = the id of the node of a
person's point it enters; `at_mouth` is no longer written. A node keeps `element` (`"confluence"`
for one the network made, `"point"` for a person's point, `"outlet"` for the closing section),
adds `name` when its point has one and `at_node: true` when N3 moved it, and has no `point`.

### D15. Ids and order

A walk of the tree from A, each node after everything it receives: at a node the incoming
branches in descending order of the accumulation of their last cell (the trunk first); a branch
that is an edge brings its upper node's elements and junction (or its subcatchment), then its
reach, then its przyrzecze; a branch without a reach brings its headwater, or the tributary at its
mouth (its subcatchment, or its junction with everything above it); then the node's junction.
Subcatchments are numbered `Z1`, `Z2`, … in that order, reaches `R1`, …, junctions `J1`, …; the
outlet is `OUT`. The hand-off lists the nodes in that order, so a node follows every node it
receives from; for one tributary at its mouth: `Z1` (headwater), `Z2` (tributary), `J1`, `R1`,
`Z3` (its przyrzecze), `J2` (at A), `OUT`, the order of Nogat's example. The same points in any
order give the same network.

*Amended 2026-11-11 by plan [`2026-11-11-network-nodes.md`](2026-11-11-network-nodes.md), N1 and N8:* the hand-off keeps this
order (each node after every node it receives), but the numbers are given by a walk from the
closing section upward, each node before the branches it receives (the trunk first, then by
descending accumulation), each kind counted on its own: the closing section is `J1` or `P1`,
nodes are `J<n>` at a confluence and `P<n>` elsewhere, and the outlet is `O`. For the closing
section alone at a confluence: `Z1` (the main river), `Z2`, `J1`, `O`. The same points in any
order still give the same ids.

## The algorithm, in order

1. Validate the request (D12); take the lock (D13); load the graph (`loaded_catchment_graph`).
2. Snap A and each point (D2) in a window of 100 m around each click; their units and fd.
3. A's catchment: `upstream_tree` of A's unit. Each point's unit must be in it, and a point in
   A's unit above A by fd, else `network_point_outside`.
4. The mouth rule (D3, amended) for every point at most 50 m above a junction of the trunk of
   the first control point below it or of the merge of its path with another point's; then,
   on the moved points and from A upward, the parents, the trunks (`trace_main_channel` of each
   control point with points above it), the junctions and the nodes and edges of every trunk
   (D4); points on one cell → `network_points_coincide`.
5. Element outlets, the unit → element table and the split units (D5, D6); ids and order (D15).
6. The window (D7), refused above the cap; the element raster; the splits (D6).
7. The check of B5 (D11).
8. The measures of every element (D8), the coverage (D9), the reaches (D10).
9. The response and its hand-off (D14); release the lock.

## API

`POST /api/delineate-network` (`api/endpoints/network.py`, registered in `api/main.py` with the
problems of the watershed routes: 404, 422, 503; `operationId` `delineate_network`). The models
are in `models/schemas.py`.

Request (`DelineateNetworkRequest`):

```json
{
  "outlet": {"id": "A", "latitude": 51.128, "longitude": 15.909, "name": "Kaczawa"},
  "points": [
    {"id": "P1", "latitude": 51.01538, "longitude": 15.890496, "name": "Kamiennik"},
    {"id": "P2", "latitude": 51.0712, "longitude": 15.8021}
  ],
  "threshold_m2": 100000
}
```

- `outlet` (`NetworkPoint`): the closing section A; `id` defaults to `"A"`.
- `points` (`NetworkPoint`, 1 to 30): `id` `^[A-Za-z0-9][A-Za-z0-9_-]{0,15}$`, the ids of the
  outlet and the points unique without regard to case; `name` optional, 1 to 100 characters,
  names the elements and nodes in the hand-off.
- `threshold_m2`: the stream network the points snap to, at least 10,000 (D1).

Response (`DelineateNetworkResponse`, 200):

```json
{
  "threshold_m2": 100000,
  "unit_threshold_m2": 10000,
  "area_km2": 238.712375,
  "area_check": {"watershed_km2": 238.712375, "elements_km2": 238.712375},
  "boundary_geojson": {"type": "Feature", "geometry": {"type": "MultiPolygon", "coordinates": []}},
  "points": [
    {"id": "A", "name": "Kaczawa", "latitude": 51.12801, "longitude": 15.90897,
     "snap_distance_m": 7.1, "at_mouth": false, "node": "J3"},
    {"id": "P1", "name": "Kamiennik", "latitude": 51.0155, "longitude": 15.88991,
     "snap_distance_m": 4.0, "at_mouth": true, "node": "Z2"}
  ],
  "subcatchments": [
    {"id": "Z1", "kind": "headwater", "to": "J1", "point": null, "reach": null,
     "watershed": {"area_km2": 61.3, "morphometry": {}, "land_cover_stats": {}}}
  ],
  "reaches": [
    {"id": "R1", "from": "J1", "to": "J2", "length_km": 5.0712, "slope_m_per_m": 0.00981,
     "slope_method": "nmt", "upstream_elevation_m": 281.4, "downstream_elevation_m": 231.66,
     "vector_length_km": 4.87, "geojson": {"type": "Feature"}}
  ],
  "junctions": [
    {"id": "J1", "kind": "confluence", "point": null, "latitude": 51.0157,
     "longitude": 15.8901, "inflows": ["Z1", "Z2"]}
  ],
  "notices": [{"code": "reach_slope_minimum", "ids": ["R3"]}],
  "handoff": {"schema": "nogat-handoff/1"}
}
```

- `area_km2` and `area_check`: A's catchment, from the cells (D11), to 6 decimals.
- `points[]`: each point where it snapped (WGS84), its distance from the click, `at_mouth`
  (D3) and its node: its subcatchment when nothing lies above it, else its junction.
- `subcatchments[]`: `kind` (`headwater`, `tributary`, `intermediate`), the node it flows into
  (`to`), the point it ends at, the reach of a przyrzecze, and its `WatershedResponse` (D8).
- `reaches[]`: D10, with the line in WGS84; `from` is the JSON name of the field `from_node`.
- `junctions[]`: `kind` (`confluence`, `point`, `outlet`), place, inflows.
- `notices[]`: `over_scs_cn_limit` (subcatchments above 250 km²) and `reach_slope_minimum`, with
  the ids; the front end words them.
- `handoff`: D14.

*Amended 2026-11-11 by plan [`2026-11-11-network-nodes.md`](2026-11-11-network-nodes.md):* `outlet.id` is required, `points`
holds 0 to 30; `points[]` lists the closing section first, each with `at_node` (was `at_mouth`)
and its `node` (`J<n>` or `P<n>`); `subcatchments[].kind` is `headwater` or `intermediate`;
`junctions[]` are the nodes, each with `name` (its point's, or null).

## Front end

Files: `js/network.js` (new IIFE `Hydrograf.network`: the points, their markers, the request,
the layers of the result and the panel section), `js/api.js` (`delineateNetwork(body)`),
`js/app.js` (the mode `network` in `setClickMode`, `onMapClick` and `MODE_HINTS`),
`js/handoff.js` (the contents of a network's hand-off; the section serves the mode that shows),
`index.html` (the button „Sieć zlewni” in `#mode-toolbar` after „Wybierz zlewnię”, the panel
section, the script), `css/app.css` (colours only from `tokens.css`, [ADR-065](../decisions/0065-nogat-visual-identity-and-archiwista-shell.md)), `js/info-texts.js`
(the (i) of the element kinds, a reach's length, slope and check length),
`instrukcja/index.html`; `python3 scripts/bump_asset_versions.py` before each commit.

1. „Sieć zlewni” opens the results column with its section and the hint „Kliknij przekrój
   zamykający A na cieku, potem punkty: dopływy przy ujściach i wodowskazy.”; the section names
   the network the points snap to („Punkty dociągane do cieków progu 10 ha”).
2. The first click places A, the next ones P1, P2, …: numbered markers that can be dragged; the
   section lists them with a name field and „Usuń”.
3. „Wyznacz sieć” (with A and at least one point) sends the request, with the loading state of
   the panel; a change of the points afterwards marks the result outdated.
4. The result: every marker moves to its snapped cell („przy ujściu” on a point D3 moved); the
   elements filled by kind (zlewnia górna, dopływ, przyrzecze), the reaches as lines with their
   ids, the junctions as dots, A's boundary. The section lists the tree from A upward, indented
   (J2 ← R1 ← J1 ← Z1, Z2; Z3), each element with its area and CN, each reach with its length and
   slope; the check „Suma elementów = zlewnia A” with both areas; the notices (elements above
   250 km², reaches with the minimum slope).
5. A click on an element, on the map or in the list, shows its parameters in the sections of
   „Wybierz zlewnię” (basic, shape, relief, drainage, land cover, soil groups, with their (i));
   a reach shows its length, slope and its source, the NMT at its ends and the BDOT10k check
   length. The hydrograph and the single watershed's hand-off are not offered for an element.
6. „Przekazanie do Hydrologa”: „Kopiuj do Hydrologa” and „Plik przekazania”
   (`<subject>.handoff.json`), with „Zawiera sieć: 5 zlewni, 2 odcinki, 3 węzły, bez opadu (opad
   sieci ustawisz w Hydrologu, w kroku „Sieć”) i bez przekrojów odcinków (n Manninga i szerokość
   uzupełnisz w Hydrologu).”
7. An error shows in the panel's error box (`showError`, `problemMessage`); with
   `details.point_id` or `details.point_ids` the markers and list rows are marked.
8. On a phone the section is the right bottom sheet (`shell.js`); the markers drag by touch.
9. Leaving the mode hides the network's layers and section, coming back shows them; „Wyczyść”
   removes the points and the result.

## Performance budget

Measured on 2026-11-10 with throwaway scripts on production's rasters (read only, a window of
4,000 × 6,000 cells, the 10 km² sub-catchments of the window standing for 40 elements);
estimated from them and from the single delineation where marked.

| Step | Measured | Budget at the cap (60 M cells) |
|---|---|---|
| Graph: snapping windows, trunks, elements of up to 50,000 units | — | < 1 s |
| Reading the six rasters | 3.2 s for 24 M cells (local GeoTIFF), 22 bytes a cell | ≤ 9 s on production; Hydroni's mosaics on the NAS are slower (a 500 km² watershed's flow paths read 6.1 s there) |
| Element raster and splits | lookup unit → element 0.42 s for 24 M cells | < 2 s |
| `zonal_summary` of all elements | 0.21 s for 24 M cells | < 1 s |
| Flow paths of all elements | 0.88 s for 40 elements | < 3 s |
| Coverage: vectorize, node, simplify | 2.7 s for 40 elements | < 8 s |
| Land cover, soils and Thiessen weights of all elements | — | about the single delineation of A's area (Wełna, 500 km², Hydroni: land cover 7.7 s, Thiessen 3.2 s) |
| Reaches: NMT at the ends, check lengths | — | < 2 s |
| **Whole request** | — | ≤ 30 s for 250 km² and 10 points on production, ≤ 75 s at the cap, within nginx's 120 s and Cloudflare's 100 s |
| **Memory** | 888 MB resident for 24 M cells with the interpreter | ≤ 2 GB a request; one per worker (D13) |
| **Response** | 44,775 vertices for 40 elements at 5 m | ≤ 3 MB |

Measured again in stage S5 (Results), on production's data, for both of its networks.

## Tests

Stage S1 (`refactor/cell-parameters`): the tests of the export
(`tests/unit/test_export_catchment_parameters.py`, among them
`test_a_delineated_watershed_gets_the_values_of_the_panel`) and of the flow paths of
`process_dem` (`tests/unit/test_flow_path.py`) pass unchanged; the tests of the moved functions
move with them.

Stage S2, unit, synthetic graphs (`tests/unit/test_network_tree.py`): a `CatchmentGraph` built
from arrays as `small_graph` of `tests/unit/test_catchment_graph.py`, a main river of eight
units with three tributaries, one of them with a tributary of its own:

1. Points at the three mouths: a junction at each confluence, the headwater above the uppermost,
   a reach and its przyrzecze between junctions and down to A, A's junction and `OUT`; every unit
   in exactly one element; the ids and order of D15 (Nogat's example for one tributary).
2. A point 200 m up a tributary: the edge to the mouth is a reach with its przyrzecze; at 40 m it
   moves to the mouth (D3), no reach. *Amended 2026-11-11:* 30 m above the merge of its path
   with another point's, far from the trunk, it moves to that merge; a gauge 5 m or 40 m above
   the confluence where a point's path enters the trunk moves to it, 60 m above keeps its place;
   a point 30 m above the point below it on one river keeps its place and its reach.
3. A gauge on the main river between two junctions: a junction of kind `point` splits the reach;
   a gauge above every junction: the headwater ends at the gauge.
4. Points on a tributary's tributary and at the tributary's mouth: the tributary's own trunk,
   headwater and junction.
5. The trunk takes the larger upstream area ([ADR-046](../DECISIONS.md#adr-046-upstream_area_km2-jako-kryterium-wyboru-galezi-w-trace_main_channel)): a point on the smaller branch of a
   confluence is a tributary, on the larger a gauge.
6. Two points in one unit, and a point in A's unit: the split specifications (the outlets of each
   unit in the order of the flow); a point that does not reach A → `network_point_outside`; two
   points on one cell, or two moved to one mouth → `network_points_coincide` (also two moved to
   one merge of their paths, D3 amended).
7. The same points in another order give the same network.

Stage S2, unit, synthetic rasters (`tests/unit/test_network_delineation.py`): a synthetic DEM of
a main river with three tributaries processed by `process_dem` with saved intermediates (the
fixture of `test_export_catchment_parameters.py`, moved to a shared fixture module):

8. Snapping: the nearest stream cell of the threshold within 100 m, the larger accumulation on a
   tie; beyond 100 m → `network_point_off_stream`.
9. A unit split by one point gives two parts, by two points three, and the parts partition the
   unit.
10. The element raster partitions A's cells (B5); with a unit left out of the window →
    `network_area_mismatch`.
11. Every element of whole units has the panel's parameters: `_build_watershed_response` on the
    graph with the element's units, the fields and tolerances of the export's test.
12. A przyrzecze's longest flow path starts and ends inside it and is as long as the fd of its
    head less the fd of the cell below its outlet; its main channel runs up its reach.
13. Reaches: the length is the fd difference and equals `get_outlet_flow_dist_m` at the
    junctions; the slope is the NMT's; a reach whose NMT does not fall gets 0.0001 and
    `"slope": "minimum"`.
14. The boundaries are a valid coverage after the simplification and their union is A's; the
    areas are exact to the cell and sum to A's.

Stage S3, unit:

15. The hand-off validates against the copied envelope with `node_provenance` and against the
    pinned Hydrolog's `hydrolog-network/1`; every key of `node_provenance` names a node of the
    payload, every subcatchment, reach and junction has an entry and `OUT` none (Nogat's step 2);
    the nodes are in the order of D15; reaches and the outlet have one inflow; there is no
    rainfall, time step or result; every `description` has at most 500 characters and no control
    character.
16. The endpoint (`TestClient`, `DEM_DIR` at the synthetic run's rasters, the graph and the
    queries faked as in `test_export_catchment_parameters.py`): the problem documents of D12
    with `details.point_id`; `Accept-Language: pl` gives the Polish texts.
17. A request while the lock is held waits, then gets 503 `network_delineation_busy`.
18. Contract: `tests/contract/test_openapi.py` finds `delineate_network` with its problems;
    `tests/contract/test_messages.py` the new message IDs.

Stage S3, database (`tests/integration/test_network_delineation_db.py`, marker `db`):
`process_dem` of the synthetic DEM into a scratch PostGIS (`tests.scratch_db`, as
`tests/integration/test_unit_run_db.py`), with land cover, soil groups and BDOT10k lines
inserted:

19. B5 and the parameters through the real queries; the land cover of the elements sums to that
    of A's boundary within 0.1 %.
20. A reach along a straight BDOT10k line has the line's length between its ends within 1 % as
    `vector_length_km`; a reach with a gap in the lines has none.
21. The response's hand-off validates as in 15.

The front end has no test runner ([ADR-068](../decisions/0068-handoff-to-hydrolog-built-by-the-api.md)): it is checked in a browser in S5;
`scripts/bump_asset_versions.py --check` runs in the gate.

**Smoke on real data (S5)**, on production's Kaczawa, read only: a throwaway stack
(`docker compose -p network-smoke`, the branch's image, a database restored from a `pg_dump` of
`hydro_db`, production's `data/nmt` mounted read only, a free port), removed afterwards.

- Network 1: A on the Kaczawa at its 238.7 km² node (51.128° N, 15.909° E, [ADR-069](../decisions/0069-pmaxtp-watershed-mean-by-thiessen-polygons.md)); P1 on the
  Kamiennik at 51.01538° N, 15.890496° E (37.23 km² as one watershed, store-migration plan, S2);
  two more tributary mouths and one gauge on the Kaczawa between them, chosen on the map at the
  smoke and recorded in Results.
- Network 2: the same points with A at the outlet of production's area (51.222825° N,
  16.179380° E, 790.6 km², a window of 58.6 M cells, near the cap).
- Accepted when: B5 holds to the cell; the Kamiennik's element equals the precise delineation of
  its snapped point (or the Kamiennik to its mouth, D3) within its unit's area; every
  subcatchment has its CN, flow path length and slope; every reach a positive slope, and its
  check length, where given, is within 15 % of its length; network 1 takes at most 30 s and
  1 GB, network 2 at most 75 s and 2 GB; both hand-offs validate against both schemas and, with
  Hydrolog's W5 merged, open in Sieć laid out with the origin of each node (the Hydrolog plan's
  risk „Hydrograf's real hand-offs”).
- The front end in a browser against that stack, on a desktop and a phone-sized window: the
  steps of the Front end section; screenshots with the Results.

## Documentation

- [`docs/decisions/0080-network-delineation-at-control-points.md`](../decisions/0080-network-delineation-at-control-points.md) and its row in
  [`docs/DECISIONS.md`](../DECISIONS.md) (with this plan).
- [`docs/ARCHITECTURE.md`](../ARCHITECTURE.md): §2.2 the endpoint (request, response, errors), §2.4 the modules
  `core/network_tree.py`, `core/network_delineation.py` and `core/cell_parameters.py`, the front
  end's module map (`js/network.js`).
- [`docs/COMPUTATION_PIPELINE.md`](../COMPUTATION_PIPELINE.md): the network (the tree, the cells, the measures, the reaches,
  B5).
- [`docs/SCOPE.md`](../SCOPE.md): the network delineation in scope (routing stays out); [`docs/PRD.md`](../PRD.md) if it
  lists the endpoints.
- [`docs/integrations/HYDROLOG.md`](../integrations/HYDROLOG.md): the network hand-off and the pin; `schemas/nogat/README.md`:
  the new copy and its SHA-256.
- [`docs/CHANGELOG.md`](../CHANGELOG.md) `[Unreleased]` `### Added`: the endpoint (S3), the mode (S4).
- [`docs/INFO_TEXTS_SOURCES.md`](../INFO_TEXTS_SOURCES.md): the sources of the new (i) (HEC-HMS Technical Reference Manual
  for the elements, Ponce's Muskingum–Cunge for the reach's length and slope).
- `frontend/instrukcja/index.html`: slides of the mode.
- `backend/scripts/README.md`: the export and `process_dem` take their measures from
  `core/cell_parameters.py`.
- [`docs/PROGRESS.md`](../PROGRESS.md) at each stage.

## Stages

Each later branch starts from the previous one; merged into `develop` with a merge commit when
its gate passes and the coordinator schedules it. No release is cut for this work now (the
coordinator, 2026-11-10: the author has not settled the versions, and no tag is set): S1 and S2
merge when green, S3 and S4 merge into `develop` in the usual way after S5.

| Stage | Branch | Content | Needs | Merged |
|---|---|---|---|---|
| S0 | `plan/network-delineation` | this plan, [ADR-080](../decisions/0080-network-delineation-at-control-points.md) | — | fast-forward, 2026-11-10 |
| S1 | `refactor/cell-parameters` | `core/cell_parameters.py` (D8), the export and `process_dem` importing it; no change of behaviour | — | `ca5a0bb`, 2026-11-10 |
| S2 | `feat/network-delineation-core` | `core/network_tree.py` (pure, on the graph: D3–D5, D15), `core/network_delineation.py` (snapping D2, window D7, splits D6, element raster, B5, measures D8, coverage D9, reaches D10), `CatchmentGraph.upstream_tree`; tests 1–14 | S1 | `30e7295`, 2026-11-10 (no change users see) |
| S3 | `feat/network-delineation-api` | endpoint, models, messages, `build_network_handoff`, the envelope's copy, the Hydrolog pin, tests 15–21, [ARCHITECTURE](../ARCHITECTURE.md), [COMPUTATION_PIPELINE](../COMPUTATION_PIPELINE.md), [SCOPE](../SCOPE.md), HYDROLOG, [CHANGELOG](../CHANGELOG.md) | S2; Nogat's step 1 merged; a Nogat release set with Hydrolog at or after its W2 | with S4, `824bebd`, 2026-11-11 |
| S4 | `feat/network-delineation-ui` | front end, guide, (i) texts and their sources, [CHANGELOG](../CHANGELOG.md) | S3 | `824bebd`, 2026-11-11 |
| S5 | on S4's branch | the smoke, Results, [PROGRESS](../PROGRESS.md) | S4 | with S4, `824bebd`, 2026-11-11 |

Deploying is the coordinator's: a new image, no migration and no data change. After S3 is in
`develop`, Nogat adds the registry edge of its D10.

## Results

**S1** (`refactor/cell-parameters`): `core/cell_parameters.py` holds `INTERMEDIATE_SUFFIXES`,
`d8_from_saved_flowdir`, `PipelineRasters`, the window (`CellWindow`, `read_cell_window`: the six
rasters and `member`, the cells measured), `terrain`, `outlet_cell`, `baseline_m`,
`flow_path_parameters`, `overland_segments`, `main_channel` and `channel_parameters`; the export
keeps the polygon (`PolygonCells`, its mask and the pyflwdir basin of its outlet). The walk of
`overland_segments` follows either a D8 grid (the saved rasters: the export, the backfill, the
network) or the downstream indices of a run (`idxs_ds`): `process_dem` keeps measuring on the
directions of its run, which differ from the saved grid at cells without NMT data, and a run by
units has only the int32 memmap of `UnitFlowPaths`, whose `path` this replaced and which is
removed. `tests/unit/test_cell_parameters.py` finds the walk equal to pyflwdir's `path` for every
cell of the synthetic DEMs, along both.

**S2** (`feat/network-delineation-core`): `core/network_tree.py` builds the tree on the graph
(D3–D5, D15) from the snapped points (`ControlPoint`: the cell, its unit and flow distance,
whether another unit drains into it, whether it is its unit's outlet cell, and its path down as far
as the mouth rule looks); `core/network_delineation.py` snaps (D2), opens the six rasters and the
NMT through `Settings` (`resolve_pipeline_raster`, now public), finds the window (D7: grown while
a label of A's catchment lies on a side, refused above 60 M cells before it is read), builds the
element raster and its splits (D6), checks B5 (D11), measures every element into a
`WatershedResponse` (D8), vectorizes the coverage (D9: rings noded in cell units, then
`coverage_simplify` at 5 m) and measures the reaches (D10); `CatchmentGraph.upstream_tree` is new.
Decided in S2, beyond the text of the plan: (1) points whose paths enter their parent's trunk
through one unit (gauges on two branches of a tributary without a point at its mouth) meet at the
confluence where their paths merge, a junction (B1), joined by an edge to their junction on the
trunk; else their edges would overlap (*superseded 2026-11-11*: the branch has a trunk of its own,
D4 amended). The mouth rule stays relative to the parent's trunk, so two such points within 50 m
of it coincide (test 6); (2) a junction on the cell of a control point (a
point at a confluence) is that point, whose trunk is then a headwater ending at it (D5); (3) an
element's main channel goes up its own stream cells only (D8: as `trace_main_channel` goes up its
units), so test 11 holds for the przyrzecza too; (4) the message IDs of the errors the core raises
(`network_point_off_stream`, `network_point_outside`, `network_points_coincide`,
`network_window_too_large`, `network_rasters_missing`, `network_area_mismatch`) are in
`core/messages.py` already; S3 adds `network_delineation_busy` and `network_delineation_failed`;
(5) `morphometry.area_km2` keeps the panel's 4 decimals, and each element carries its area exact
to the cell (6 decimals) for the hand-off. Tests 1–14 in `tests/unit/test_network_tree.py` and
`tests/unit/test_network_delineation.py`, on a synthetic graph and on `river_network_dem` of
`tests/fixtures/pipeline_run.py` (the export's process_dem fixture, now shared), plus the growth
and the cap of the window and the errors of the rasters. Smoke, read only, on production's rasters
and database: the Kamiennik (A at 51.01538° N, 15.890496° E, its three largest tributaries at
their mouths and a gauge) gives 37.223575 km² in 8 elements, B5 to the cell, a valid coverage of
5,259 vertices, reach slopes of 7.0–9.5 ‰ from the NMT and BDOT10k check lengths 4–6 % shorter
than the reaches, in 1.8 s after the graph is loaded (548 MB peak). The Kaczawa node (A at
51.128° N, 15.909° E, 240.3 km², with the Kamiennik and the three largest tributaries) was
refused by B5: production's database held 108 of its 41,515 units of 1 ha otherwise than the
label raster `10_subcatchments_10000`, so the elements held 9,548,941 cells and the graph
9,613,121 (500 `network_area_mismatch`). Both came from one run, cut two ways: the rows by flow
topology, the rasters by the boundary polygon, the divide of the run of 2026-10-30, so 64,321
cells of the kept units (70 units whole, 38 in part) had no raster data and 6,540 cells of the
rasters kept the labels of 31 deleted units. Production's rasters were re-cut to the units of
the database on 2026-11-10 (runbook 2026-11-10, §11): since then every unit equals its labels
at the four thresholds. With the check bypassed in a throwaway script the same network took
6.1 s for a window of 5,324 × 3,482 cells, 1.30 GB peak (0.94 GB with `GDAL_CACHEMAX=64`).

**S3** (`feat/network-delineation-api`): `POST /api/delineate-network` (`api/endpoints/network.py`,
the models in `models/schemas.py`) runs `delineate_network` under a `threading.Lock` of the worker
(D13: a request waits 15 s, then 503 `network_delineation_busy` with `details.wait_s`; a failure
that is not a Hydrograf error is 500 `network_delineation_failed`) and answers as the section API
gives it; `core/handoff.py::build_network_handoff` writes the hand-off of D14 in the order of D15.
The envelope is the copy of Nogat `8848c26` (SHA-256 `84c6856d…42ed`), Hydrolog is pinned at
`930915d` of Nogat's release set candidate-3 (`b0ac85b`), which has the `description` of a node.
Decided in S3, beyond the text of the plan: (1) the subject puts the count in parentheses,
„Kaczawa, sieć (3 zlewnie)”: „sieć 3 zlewnie” is not Polish, and the subject names the hand-off's
file (S4), where a colon is not allowed; (2) a confluence's description names the points of the
branches that join it from the side (`Junction.tributaries` of `core/network_tree.py`), not a gauge
on the trunk above it; (3) `at_mouth` is in a subcatchment's origin only when true, the NMT at an
end of a reach only where it has data; (4) the network's `description` gives the counts
of its subcatchments, reaches and junctions and says that the rainfall and the sections are given
in Hydrolog; the names of the points refuse control characters (400), and a description above 500
characters (a confluence of many named points) is cut there; (5) the API's environment caps
GDAL's block cache at 64 MB (`GDAL_CACHEMAX` in `docker-compose.yml`), so a network does not keep
the rasters it read a second time (S2's measure above), within D13's two networks in 8 GB. Tests
15–18 in `tests/unit/test_network_endpoint.py` and `tests/contract/test_openapi.py`: the hand-off
validates against the copied envelope and Hydrolog's `hydrolog-network/1`; Hydrolog's
`read_network` reads its payload once a rainfall and a section of every reach are added (what the
person gives in Sieć), and `route_schematic` with `structure_only` lays it out as it is handed off;
the problems of D12 in both languages; a request waits for the lock, then gets 503. Tests 19–21 in
`tests/integration/test_network_delineation_db.py`, on a scratch PostGIS with the land cover, the
soil groups and BDOT10k lines inserted: the elements' land cover sums to A's within 0.1 %; a reach
along a straight BDOT10k line gets 0.36 km as its check length, the line between its ends and its
36 cells; a reach across a gap of 60 m in the lines gets none. On the synthetic DEM, A at the outlet
with three tributary mouths and a gauge clicked 20 m beside the main river give 8 subcatchments, 4
reaches and 5 junctions, B5 to the cell (3.74 km²), in 0.14 s; Hydrolog's command line
(`hydrolog route schematic --structure-only`) lays out its payload. Not measured in S3: production's
networks (S5).

**S4** (`feat/network-delineation-ui`, on S3's branch): the mode „Sieć zlewni” after „Wybierz
zlewnię” (`js/network.js`, the views of the panel in `js/app.js`, `delineateNetwork` in
`js/api.js`, the network's hand-off in `js/handoff.js`), the six (i) of the element kinds and of
a reach's length, slope and check length with the section „Sieć zlewni” of
[`docs/INFO_TEXTS_SOURCES.md`](../INFO_TEXTS_SOURCES.md) (87 rows, all verified), and in the guide and the presentation the
chapter 06 „Sieć zlewni” (slides 27–28 of 33) and a fifth card on slide 9. Decided in
S4, beyond the text of the plan: (1) a click on the map always places a point; an element or a
reach is selected by its label on the map or its row in the tree, so a point can be placed inside
an element already drawn; (2) the watershed of „Wybierz zlewnię” leaves the map in the mode and
comes back after it, with its hydrograph; (3) the panel keeps the loading state, the error and the
bin of each view, so a network delineated in the mode survives a visit to another mode; (4) Esc
only hides the panel in the mode (it does not clear the points); (5) the hand-off is disabled while
the result is outdated (a point added, removed or dragged after the run); (6) after a run the
markers take their snapped places; (7) a reach's table names „Źródło spadku” (the NMT at its
ends, or the minimum of 0.1 ‰). Checked in a browser on production's data (the Kamiennik, read
only): the steps of the Front end section on a desktop and an iPhone 13, the mode switch both
ways, the download and the copy of the hand-off, which validate against both schemas.

**S5** (on S4's branch, 2026-11-11), on production's Kaczawa after the re-cut of its rasters,
read only. Instead of the stack of the Tests section (an image and a restored dump), the branch's
API ran from the worktree under uvicorn on production's `hydro_db` in a session with
`default_transaction_read_only=on`, with production's `data/nmt` and `frontend/data`,
`GDAL_CACHEMAX=64` and one worker, and the branch's front end in an nginx container on a free
port; both were removed afterwards. Peak memory is the `VmHWM` of a fresh API process, which holds
0.43 GB (423,344 KiB) with the graph before the request. The points: P1 the Kamiennik at
51.01538° N, 15.890496° E; P2 and P3 the next two largest tributaries of the Kaczawa above A
(32.78 km² at 51.087537° N, 15.876802° E and 25.45 km² at 51.009992° N, 15.903832° E, clicked 30 m
up from their mouths); G a gauge on the Kaczawa between P2's and P1's mouths (51.048992° N,
15.873931° E); threshold 10 ha.

- Network 1, A at the Kaczawa node (51.128° N, 15.909° E, snapped 11.8 m): 240.328025 km², B5 to
  the cell (elements 240.328025 km²), 8 subcatchments, 4 reaches and 5 junctions; P1, P2 and P3
  moved to their mouths (D3), G on the Kaczawa. A window of 5,324 × 3,482 cells, 6.6–8.1 s in
  three runs (the rasters read in 2.6–3.5 s), 1.04 GB peak (1,018,904–1,020,000 KiB, 0.97 GiB),
  a response of 1.53 MB. The Kamiennik's element is 37.2250 km², as the precise delineation of
  its snapped point; P2's and P3's elements equal theirs too (32.7831 and 25.4462 km²). CN
  60.9–69.8, flow paths 4.2–20.4 km; the reaches 1.30, 5.71, 5.95 and 7.04 km with slopes of
  5.79, 4.49, 4.03 and 3.42 ‰ from the NMT, their BDOT10k check lengths 5.3–7.1 % shorter.
- Network 2, A at the outlet of the area (51.222825° N, 16.179380° E, snapped 1.4 m): 792.008925
  km² (the basin of the tables), B5 to the cell, 11 subcatchments, 6 reaches and 6 junctions, the
  notice `over_scs_cn_limit` on the headwater of 430.72 km². A window of 8,143 × 7,194 cells
  (58.6 M), 22.6–24.2 s in two runs (the rasters read in 6.7–8.7 s, the elements and their
  coverage by 10.8–11.8 s, the measures by 22.3–24.0 s), **2.30 GB peak** (2,246,688–2,247,004
  KiB, 2.14 GiB; sampled, the resident size passes 2 GB as the measures start, after the
  coverage), a response of 3.07 MB. The request adds 1.83 GB to the process, 31 bytes a cell of
  the window, against the 22 of the Performance budget. The Kaczawa above J5 is the smaller branch
  (the headwater of 430.72 km² is the larger), so A's trunk does not run up it: G and P2 both
  hang on A's trunk, their paths meet at the confluence of P2's tributary (S2's decision 1), and
  the mouth rule, relative to A's trunk, leaves P2 where it was clicked: a reach of 34 m (16.4 ‰)
  from P2 to that confluence and a przyrzecze of 0.0004 km². P1 and P3 moved to their mouths as
  in network 1, and the elements above G are those of network 1.
- The hand-offs of both networks validate against the copied envelope and Hydrolog's
  `hydrolog-network/1`, `node_provenance` names every node but `OUT`; Hydrolog `930915d` reads
  them with `read_network` once a rainfall (beta, 50 mm in 120 min) and the section of each reach
  (n 0.035, 4 m) are added (18 and 24 nodes), and `hydrolog route schematic --network-file …
  --structure-only` lays them out as handed off (8 lines on a grid of 10 × 2, 11 lines on 15 × 5).
- The front end against that stack, network 1 placed at zoom 17 (at the zoom that shows the
  whole network a click is some 30 m wide: there P1 snapped 80 m above its mouth and P3 onto the
  Kaczawa), on a desktop (1544 × 1055) and an iPhone 13: the points, „Wyznacz sieć” (5.6 s), the
  same 8 subcatchments, 4 reaches and 5 junctions, the Kamiennik's element and the reach R2
  selected by their rows, „Plik przekazania” (`Kaczawa, sieć (8 zlewni).handoff.json`, 14,088
  bytes) and „Kopiuj do Hydrologa” (14,040 characters), both valid against both schemas and read
  by `read_network`; on the phone the bottom sheet „Sieć” runs it.

Accepted as the Tests section asks, except memory: network 1 takes 1.04 GB of its 1 GB (within
1 GiB) and network 2 2.30 GB of its 2 GB; both are well within their times (8.1 s of 30 s, 24.2 s
of 75 s), and two networks at once (D13) stay within the 8 GB of the host. P2's reach of 34 m in
network 2 follows the rules of S2 and is not refused.

**After S5** (on S4's branch, 2026-11-11, the coordinator's decisions on the two open points of
S5: the memory budget stands, and the mouth rule applies at every junction).

- Memory (`87bb51a`, D7 amended): the window is read without the slope, which is read for the
  one `zonal_summary` of all elements and dropped; the labels are dropped once the element
  raster holds them, the labels of the stream cells of the units kept for the main channels;
  each element is measured in its frame of views of the window; the flow paths find their heads
  overall and on the boundary in one numba pass with `np.argmax`'s choice of ties and NaN (no
  mask per candidate cell, no float copy of a frame), the overland segment reads the DEM at its
  two ends, `d8_from_saved_flowdir` holds one mask at a time. The responses of both networks
  and of six synthetic ones are bit-equal to those of `c8f4346`. Measured with the stack of S5
  (a fresh uvicorn process per request, production's data read only, `GDAL_CACHEMAX=64`,
  VmHWM; 0.42 GB before the request), `c8f4346` and the new code side by side, twice each:
  network 1 1,019,768–1,020,072 → 899,576–899,940 KiB (1.04 → 0.92 GB), 4.9 s both; network 2
  2,247,532–2,248,656 → 1,728,548–1,728,680 KiB (2.30 → 1.77 GB), 15.4–15.6 → 13.8 s. Its peak
  now lies at the element raster and the zonal summary (21 bytes a cell held), not in the
  measures. The host was less loaded than at S5 (the same code took 6.6–8.1 s and 22.6–24.2 s
  then).
- The mouth rule (D3 amended): network 1 is unchanged (bit-equal). In network 2 P2 moves to the
  mouth of its tributary (23.0 m from the click, `at_mouth`), so the reach of 34 m and the
  przyrzecze of 0.0004 km² are gone: 10 subcatchments, 5 reaches and 6 junctions, B5 to the cell
  (792.008925 km²). J4, the confluence of P2's tributary with the Kaczawa, receives R3 (from G's
  J3, 5.95 km), Z7 (its przyrzecze, 12.76 km²) and Z8 (P2's tributary at its mouth, 32.78 km², as
  in network 1); the final confluence J5, where the Kaczawa joins the larger branch, receives
  Z1 (the headwater, 430.72 km², `over_scs_cn_limit`), R4 (from J4, 23.36 km, 3.12 ‰) and Z9
  (its przyrzecze, 103.18 km²); A's J6 receives R5 (14.11 km) and Z10 (44.74 km²). Both
  hand-offs validate against both schemas; `read_network` reads them (18 and 22 nodes) and
  `route schematic --structure-only` lays them out.
- Tests: the flow paths of a frame of 1 M cells take less than 2 bytes a cell
  (`test_cell_parameters.py`; 6.1 MB with `c8f4346`); the heads equal `np.argmax`'s on 24
  random watersheds with ties, NaN and nodata (`test_divide_flow_path.py`); in
  `test_network_tree.py` a point 30 m above the merge of its path with another point's enters
  it, two points moved to one merge are refused, a gauge 5 m or 40 m above a confluence enters
  it (60 m: it keeps its place), a point 30 m above the point below it on one river keeps its
  reach.

Accepted: both networks are now within the memory and the time of the Tests section.

**Merged and deployed** (2026-11-11): S3, S4 and S5 entered `develop` with the merge `824bebd`
of `feat/network-delineation-ui`, whose tree is that of the branch's head `7dc958d`, on which
`scripts/gate.sh` passed (2,088 tests passed, 166 deselected, coverage 86.65 %). The Hydroni
instance (`127.0.0.1:8081`) runs `824bebd` since 2026-11-11 (its image rebuilt from it); its
smoke there: a network of 250.39 km² whose elements equal A's catchment (B5), 4 subcatchments,
2 reaches and 2 junctions, in 16.6 s warm. Production (`127.0.0.1:8080`) is not redeployed: it
still runs `894810c` with the rasters re-cut on 2026-11-10 at 23:53 CET, and its deployment
waits for the author's decision. Nogat added the registry edge of its D10 the same day (its
step 4, `fa56e90`: Hydrograf → Hydrolog by `file` with `hydrolog-network/1`, and the route of
`POST /api/delineate-network`), which closes its plan of `node_provenance`.

**Short and flat reaches** (2026-11-11, `fix/short-reaches`, merged with `add1a9f`; D10 amended):
the author's kaczawa2 network stopped in Hydrolog at a reach of 50.4 m of the minimum slope, P2
50 m above the confluence where another point's tributary joins (the NMT rose 400.11 → 400.58 m),
which Hydrolog's Muskingum-Cunge refuses at any time step (`unstable_timestep`). The notices and
the lag of D10's amendment; the gate on `2aaca26`: 2,122 passed, 170 deselected, coverage
86.98 %.

**Two kinds of subcatchment for the person** (2026-11-11, the author's decision after reviewing
kaczawa2; `feat/network-two-kinds`, merged with `a2e5d88`, and `fix/confluence-headwater-point`,
merged with `eb3b7d4`; D14 amended): which of the headwater and the uppermost tributary of a
junction is the headwater follows the larger upstream area, often not the river the person
expects, and changes nothing in the computation; the map, its legend, the tree, the (i) and the
hand-off's names know dopływ and przyrzecze, A's catchment is outlined only as a whole („Zlewnia
A (całość)”), and the kind `headwater` of the API stays.

**After the author's report on kaczawa2** (2026-11-11, `fix/network-tree-trunk`, D4 amended):
the network of A at the confluence of the Nysa Szalona and the Kaczawa (51.15636° N, 16.07643° E,
747.27 km²) with nine points, threshold 10 ha. A's trunk runs up the Nysa Szalona (430.72 km² at
P1, the Kaczawa 316.55 km²), so the Kaczawa's four points, all on its tributaries (P2 Wilcza, P3
Kamiennik, P4 Świerzawa, P8 Bukowica), entered A's junction as one branch without a point at its
mouth. P8 snapped to the outlet cell of its unit, 5 m above the mouth of the Bukowica (19.58 km²)
into the Kaczawa (50.94 km² above the mouth), and its path met another point's only at the mouth
of the Świerzawa, 1.84 km lower: R6 ran from P8 to there, its przyrzecze Z12 of 52.29 km²
holding the upper Kaczawa. Now the branch's trunk is the Kaczawa: a junction at the Bukowica's
mouth receives the headwater of 50.94 km² and P8 at its mouth (D3), R6 runs 1.84 km down the
Kaczawa to the Świerzawa's mouth with a przyrzecze of 1.36 km², and the confluences below (P4,
P3, P2) are as they were; 19 subcatchments, 9 reaches and 10 junctions (18, 9 and 9 before), B5
to the cell (747.265675 km²), the preview equal to the full run (ids, kinds, areas, reach
lengths). The same points in 10 random orders and reversed gave the tree of the request's order
both before and after: the order of the points was not the cause. No przyrzecze of the network
holds a river larger than the one its reach brings to it (the largest such river: 28.75 km² into
R1, which brings 123.86 km² there). Merged with `15e72e8`; the gate on `cbe6ad2`: 2,133 passed,
170 deselected, coverage 86.99 %.

**A node at a confluence** (2026-11-11, `fix/network-node-confluence`, D3 and D5 amended): the
author's network of A at the confluence of the Nysa Szalona and the Kaczawa with one point, P1,
7.1 m above A on the Nysa Szalona (51.15631° N, 16.07636° E), threshold 10 ha. A lies at the
head cell of its unit, where the Nysa Szalona (430.72 km², A's trunk) and the Kaczawa
(316.545 km²) meet, and P1 at the outlet cell of the Nysa Szalona's unit. The mouth rule left P1
in place, since no other point's path entered A's cell: R1 ran 7.1 m from P1 to A, and its
przyrzecze Z2 („Przyrzecze odcinka R1”, 316.55 km²) held the whole Kaczawa and A's own 14 cells
(0.00035 km²). Now P1 enters A at its mouth (Z1 „Dopływ do ujścia przy P1”, 430.72 km²) and the
Kaczawa is Z2 „Dopływ do przekroju A” (316.5455 km² with A's own cells): J1 = A receives Z1 and
Z2, no reach; B5 to the cell (747.265675 km²), the preview equal to the full run. In the network
of nine points of the report above, P1 has points above it (its junction J5): its reach R5 of
7.1 m to A and that reach's przyrzecze Z10 of 0.0003 km² are gone the same way, J5 enters A's
junction at its mouth and A's own cells join the przyrzecze of the Kaczawa's reach into A
(103.1775 → 103.1779 km²); 18 subcatchments, 8 reaches and 10 junctions (19, 9 and 10 before),
the other elements as they were. Two units enter the cell of every junction of both networks,
so the only river of D5 is the Kaczawa at A in the network of one point; the same points in 10
random orders and reversed gave the same trees. Merged with `a46adb4`; the gate on `864f69d`, the
same tree: 2,155 passed, 170 deselected, coverage 87.09 %. Hydroni (`127.0.0.1:8081`) and the
review instance kaczawa2 (`127.0.0.1:8082`) run `a46adb4` since 2026-11-11 (their images rebuilt
from it); production still runs `894810c` until the author has reviewed kaczawa2.

## Not in this plan

- Routing, the reach sections and a hydrograph of the network or of an element in Hydrograf:
  Hydrolog's (SCOPE keeps routing out).
- A network whose window exceeds 60 M cells is refused, not computed on coarser units (the
  coordinator, 2026-11-10). A stage that delineates such a network on coarser units is later
  work, not part of S1–S5.
- Positions of the nodes (Sieć lays the network out); `nash_estimation` in the runoff
  (Hydrolog's A5, optional for producers); a network handed back from Hydrolog.
