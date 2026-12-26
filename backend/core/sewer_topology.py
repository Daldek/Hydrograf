"""Sewer topology parser and validator.

Parses user-provided sewer data (Format A: points with downstream_id,
Format B: points + lines) into a unified ParsedTopology structure.
Validates topology consistency with structured error reporting.
"""

from __future__ import annotations

import logging
import math
from collections import defaultdict, deque
from dataclasses import dataclass, field
from graphlib import CycleError, TopologicalSorter
from typing import Any

import geopandas as gpd
import numpy as np
import pandas as pd
from affine import Affine
from shapely.geometry import LineString

logger = logging.getLogger(__name__)

VALID_ROLES = {"inlet", "outlet", "junction", "storage"}


@dataclass
class ParsedTopology:
    """Unified result of parsing both input formats."""

    nodes: list[dict[str, Any]] = field(default_factory=list)
    edges: list[dict[str, Any]] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    source_format: str = "points_only"


class TopologyValidationError(Exception):
    """Raised when topology data fails validation."""

    def __init__(self, errors: list[dict[str, Any]]) -> None:
        self.errors = errors
        messages = [e["message"] for e in errors]
        super().__init__(
            f"Topology validation failed ({len(errors)} errors):\n"
            + "\n".join(f"  - {m}" for m in messages)
        )


def _identifier(value: Any) -> str | None:
    """Return the id or the role in a cell of a table, None for an empty one.

    A column of whole numbers with an empty cell is read as floats: 2.0 is the id 2.
    """
    if pd.isna(value):
        return None
    if isinstance(value, float) and value.is_integer():
        return str(int(value))
    return str(value).strip() or None


def _invert_role_mapping(role_mapping: dict[str, Any]) -> dict[Any, str]:
    """Invert {canonical: user_value} -> {user_value: canonical}."""
    return {_identifier(v): k for k, v in role_mapping.items()}


def _parse_nodes(
    points_gdf: gpd.GeoDataFrame,
    field_mapping: dict[str, Any],
    role_lookup: dict[Any, str],
) -> list[dict[str, Any]]:
    """Extract nodes from points GeoDataFrame."""
    id_col = field_mapping["node_id"]
    role_col = field_mapping["node_role"]

    nodes = []
    for _, row in points_gdf.iterrows():
        geom = row.geometry
        raw_role = _identifier(row[role_col])
        canonical_role = role_lookup.get(raw_role, raw_role)

        node = {
            "id": _identifier(row[id_col]),
            "role": canonical_role,
            "x": geom.x,
            "y": geom.y,
        }

        # The heights that decide the burning of an inlet [m]
        for attr, name in (("invert_elev", "invert_elev_m"), ("depth", "depth_m")):
            col = field_mapping.get(attr)
            if col and col in points_gdf.columns:
                val = row[col]
                node[name] = None if (val is None or val != val) else float(val)

        # Extended attributes
        for attr in (
            "diameter",
            "rim_elevation",
            "max_depth",
            "ponded_area",
            "outfall_type",
            "manning",
            "material",
            "cross_section",
            "width",
            "height",
        ):
            col = field_mapping.get(attr)
            if col and col in points_gdf.columns:
                val = row[col]
                node[attr] = None if (val is None or val != val) else val

        nodes.append(node)

    return nodes


def _generate_edges_from_downstream(
    nodes: list[dict[str, Any]],
    points_gdf: gpd.GeoDataFrame,
    field_mapping: dict[str, Any],
) -> list[dict[str, Any]]:
    """Format A: generate LineString edges from downstream_id column."""
    ds_col = field_mapping["downstream_id"]
    id_col = field_mapping["node_id"]

    node_by_id = {n["id"]: n for n in nodes}
    edges = []

    for _, row in points_gdf.iterrows():
        from_id = _identifier(row[id_col])
        to_id = _identifier(row.get(ds_col))
        if to_id is None:
            continue  # outlet — no downstream

        from_node = node_by_id[from_id]
        to_node = node_by_id.get(to_id)
        if to_node is None:
            # Unknown target — record edge stub; validation will catch it
            geom = LineString(
                [(from_node["x"], from_node["y"]), (from_node["x"], from_node["y"])]
            )
        else:
            geom = LineString(
                [(from_node["x"], from_node["y"]), (to_node["x"], to_node["y"])]
            )

        edges.append(
            {
                "from_id": from_id,
                "to_id": to_id,
                "geometry": geom,
                "source": "auto_generated",
            }
        )

    return edges


def _parse_edges_from_lines(
    nodes: list[dict[str, Any]],
    lines_gdf: gpd.GeoDataFrame,
    field_mapping: dict[str, Any],
) -> list[dict[str, Any]]:
    """Format B: parse edges from lines GeoDataFrame with from_node/to_node."""
    from_col = field_mapping["edge_from"]
    to_col = field_mapping["edge_to"]

    edges = []
    for _, row in lines_gdf.iterrows():
        edge = {
            "from_id": _identifier(row[from_col]),
            "to_id": _identifier(row[to_col]),
            "geometry": row.geometry,
            "source": "user_data",
        }

        # Pipe attributes from line layer
        for attr in (
            "diameter",
            "width",
            "height",
            "cross_section",
            "manning",
            "material",
            "invert_elev",
        ):
            col = field_mapping.get(attr)
            if col and col in lines_gdf.columns:
                val = row[col]
                edge[attr] = None if (val is None or val != val) else val

        edges.append(edge)

    return edges


def _validate_topology(
    nodes: list[dict[str, Any]], edges: list[dict[str, Any]]
) -> list[dict[str, Any]]:
    """Validate topology consistency. Returns list of error dicts (empty=OK)."""
    errors: list[dict[str, Any]] = []

    # 1. Duplicate IDs
    seen_ids: dict[str, int] = defaultdict(int)
    for node in nodes:
        seen_ids[node["id"]] += 1
    for nid, count in seen_ids.items():
        if count > 1:
            errors.append(
                {
                    "type": "duplicate_id",
                    "node_id": nid,
                    "message": f"Node id={nid} appears {count} times",
                }
            )
    if errors:
        return errors  # can't continue with duplicate IDs

    node_ids = {n["id"] for n in nodes}

    # 2. Invalid roles
    for node in nodes:
        if node["role"] not in VALID_ROLES:
            errors.append(
                {
                    "type": "invalid_role",
                    "node_id": node["id"],
                    "message": (
                        f"Node id={node['id']}: role '{node['role']}' "
                        f"not in {VALID_ROLES}"
                    ),
                }
            )

    # 3. Direction mismatch: inlet should not be to_node, outlet should not be from_node
    node_role_by_id = {n["id"]: n["role"] for n in nodes}
    for edge in edges:
        to_role = node_role_by_id.get(edge["to_id"])
        from_role = node_role_by_id.get(edge["from_id"])
        if to_role == "inlet":
            errors.append(
                {
                    "type": "direction_mismatch",
                    "node_id": edge["to_id"],
                    "message": (
                        f"Edge {edge['from_id']}→{edge['to_id']}: "
                        f"node {edge['to_id']} is inlet "
                        "(should not be downstream target)"
                    ),
                }
            )
        if from_role == "outlet":
            errors.append(
                {
                    "type": "direction_mismatch",
                    "node_id": edge["from_id"],
                    "message": (
                        f"Edge {edge['from_id']}→{edge['to_id']}: "
                        f"node {edge['from_id']} is outlet "
                        "(should not be upstream source)"
                    ),
                }
            )

    # 4. Downstream map + outlet/missing_downstream checks
    downstream_map: dict[str, str] = {}
    for edge in edges:
        downstream_map[edge["from_id"]] = edge["to_id"]

    for node in nodes:
        nid = node["id"]
        has_downstream = nid in downstream_map

        if node["role"] == "outlet" and has_downstream:
            errors.append(
                {
                    "type": "outlet_has_downstream",
                    "node_id": nid,
                    "message": (
                        f"Outlet id={nid} has downstream_id="
                        f"{downstream_map[nid]} — outlets must be terminal"
                    ),
                }
            )

        if node["role"] != "outlet" and not has_downstream:
            errors.append(
                {
                    "type": "missing_downstream",
                    "node_id": nid,
                    "message": (
                        f"{node['role'].capitalize()} id={nid} has no downstream_id"
                    ),
                }
            )

    # 5. Edge targets exist (orphan edges + missing_target)
    has_broken_refs = False
    for edge in edges:
        if edge["from_id"] not in node_ids:
            errors.append(
                {
                    "type": "orphan_edge",
                    "node_id": edge["from_id"],
                    "message": f"Edge from_node={edge['from_id']}: no matching point",
                }
            )
            has_broken_refs = True
        if edge["to_id"] not in node_ids:
            errors.append(
                {
                    "type": "orphan_edge",
                    "node_id": edge["to_id"],
                    "message": f"Edge to_node={edge['to_id']}: no matching point",
                }
            )
            errors.append(
                {
                    "type": "missing_target",
                    "node_id": edge["from_id"],
                    "message": (
                        f"Node id={edge['from_id']}: downstream_id="
                        f"{edge['to_id']} not found"
                    ),
                }
            )
            has_broken_refs = True

    if has_broken_refs:
        return errors  # can't check topology with broken references

    # 6. Cycles, and nodes whose water reaches several outlets: every pipe counts, a
    # node of the lines may have more than one
    below: dict[str, set[str]] = {node_id: set() for node_id in node_ids}
    for edge in edges:
        below[edge["from_id"]].add(edge["to_id"])
    try:
        upwards = list(TopologicalSorter(below).static_order())
    except CycleError as error:
        cycle = error.args[1][::-1]  # as the water runs
        errors.append(
            {
                "type": "cycle_detected",
                "node_id": cycle[0],
                "message": f"Cycle: {' → '.join(cycle)}",
            }
        )
        return errors
    roles = {node["id"]: node["role"] for node in nodes}
    reached: dict[str, set[str]] = {}
    for node_id in upwards:  # the nodes below come first
        ends = [reached[other] for other in below[node_id]]
        reached[node_id] = set().union(*ends)
        if roles[node_id] == "outlet":
            reached[node_id].add(node_id)
        if len(reached[node_id]) > max(map(len, ends), default=1):
            errors.append(
                {
                    "type": "several_outlets",
                    "node_id": node_id,
                    "message": (
                        f"Node id={node_id}: its water reaches the outlets "
                        f"{', '.join(sorted(reached[node_id]))}, and nothing says how "
                        "it divides — give each node one outlet"
                    ),
                }
            )

    if errors:
        return errors

    # 7. Component analysis (undirected BFS)
    adj: dict[str, set[str]] = defaultdict(set)
    for edge in edges:
        adj[edge["from_id"]].add(edge["to_id"])
        adj[edge["to_id"]].add(edge["from_id"])

    component_map: dict[str, int] = {}
    comp_id = 0
    for node in nodes:
        nid = node["id"]
        if nid in component_map:
            continue
        queue: deque[str] = deque([nid])
        component_map[nid] = comp_id
        while queue:
            cur = queue.popleft()
            for neighbor in adj.get(cur, set()):
                if neighbor not in component_map:
                    component_map[neighbor] = comp_id
                    queue.append(neighbor)
        comp_id += 1

    components: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for node in nodes:
        cid = component_map.get(node["id"], -1)
        components[cid].append(node)

    for comp_nodes in components.values():
        roles_in_comp = {n["role"] for n in comp_nodes}
        ids_in_comp = {n["id"] for n in comp_nodes}

        if "outlet" not in roles_in_comp:
            errors.append(
                {
                    "type": "no_outlet",
                    "node_id": None,
                    "message": f"Component {ids_in_comp} has no outlet",
                }
            )
        if "inlet" not in roles_in_comp:
            errors.append(
                {
                    "type": "no_inlet",
                    "node_id": None,
                    "message": f"Component {ids_in_comp} has no inlet",
                }
            )

    return errors


# D8 direction offsets: value → (drow, dcol)
_D8_OFFSETS = {
    1: (0, 1),  # E
    2: (1, 1),  # SE
    4: (1, 0),  # S
    8: (1, -1),  # SW
    16: (0, -1),  # W
    32: (-1, -1),  # NW
    64: (-1, 0),  # N
    128: (-1, 1),  # NE
}


def _get_capture_zone(
    row: int,
    col: int,
    fdir: np.ndarray,
) -> set[tuple[int, int]]:
    """Get inlet capture zone: the cell + 8-neighbors whose fdir points to it."""
    nrows, ncols = fdir.shape
    zone = {(row, col)}
    for dr in (-1, 0, 1):
        for dc in (-1, 0, 1):
            if dr == 0 and dc == 0:
                continue
            nr, nc = row + dr, col + dc
            if 0 <= nr < nrows and 0 <= nc < ncols:
                neighbor_fdir = int(fdir[nr, nc])
                offset = _D8_OFFSETS.get(neighbor_fdir)
                if offset and (nr + offset[0], nc + offset[1]) == (row, col):
                    zone.add((nr, nc))
    return zone


def _trace_fdir_downstream(
    row: int,
    col: int,
    fdir: np.ndarray,
    max_steps: int = 10_000,
) -> set[tuple[int, int]]:
    """Trace fdir downstream from a cell. Returns set of visited cells."""
    nrows, ncols = fdir.shape
    path: set[tuple[int, int]] = set()
    r, c = row, col
    for _ in range(max_steps):
        if (r, c) in path:
            break
        path.add((r, c))
        direction = int(fdir[r, c])
        offset = _D8_OFFSETS.get(direction)
        if offset is None:
            break
        nr, nc = r + offset[0], c + offset[1]
        if not (0 <= nr < nrows and 0 <= nc < ncols):
            break
        r, c = nr, nc
    return path


def node_cell(node: dict[str, Any], transform: Affine) -> tuple[int, int]:
    """Return the row and column of the raster cell that contains a node."""
    col, row = ~transform @ (node["x"], node["y"])
    return math.floor(row), math.floor(col)


def validate_against_fdir(
    topology: ParsedTopology,
    fdir: np.ndarray,
    transform: Affine,
) -> list[dict[str, Any]]:
    """Check for feedback loops in the sewer topology.

    An outlet's downstream fdir path must not reach any inlet's capture zone in
    the same component.
    """
    errors: list[dict[str, Any]] = []
    nrows, ncols = fdir.shape

    # Map nodes to raster cells (local dict — do not mutate topology nodes)
    node_cells: dict[str, tuple[int, int]] = {}
    for node in topology.nodes:
        node_cells[node["id"]] = node_cell(node, transform)

    # Build component map from edges
    adj: dict[str, set[str]] = defaultdict(set)
    for edge in topology.edges:
        adj[edge["from_id"]].add(edge["to_id"])
        adj[edge["to_id"]].add(edge["from_id"])

    component_map: dict[str, int] = {}
    comp_id = 0
    for node in topology.nodes:
        nid = node["id"]
        if nid in component_map:
            continue
        queue = deque([nid])
        component_map[nid] = comp_id
        while queue:
            cur = queue.popleft()
            for neighbor in adj.get(cur, []):
                if neighbor not in component_map:
                    component_map[neighbor] = comp_id
                    queue.append(neighbor)
        comp_id += 1

    # Build capture zones for inlets per component
    comp_inlet_zones: dict[int, dict[str, set[tuple[int, int]]]] = defaultdict(dict)
    for node in topology.nodes:
        if node["role"] == "inlet":
            r, c = node_cells[node["id"]]
            if 0 <= r < nrows and 0 <= c < ncols:
                cid = component_map[node["id"]]
                comp_inlet_zones[cid][node["id"]] = _get_capture_zone(r, c, fdir)

    # For each outlet, trace fdir downstream and check for inlet capture zones
    for node in topology.nodes:
        if node["role"] != "outlet":
            continue
        r, c = node_cells[node["id"]]
        if not (0 <= r < nrows and 0 <= c < ncols):
            continue

        cid = component_map[node["id"]]
        inlet_zones = comp_inlet_zones.get(cid, {})
        if not inlet_zones:
            continue

        all_zone_cells: dict[tuple[int, int], str] = {}
        for inlet_id, zone in inlet_zones.items():
            for cell in zone:
                all_zone_cells[cell] = inlet_id

        path = _trace_fdir_downstream(r, c, fdir)
        for cell in path:
            if cell in all_zone_cells:
                inlet_id = all_zone_cells[cell]
                errors.append(
                    {
                        "type": "feedback_loop",
                        "node_id": node["id"],
                        "message": (
                            f"Outlet id={node['id']} drains to inlet "
                            f"id={inlet_id} capture zone"
                        ),
                    }
                )
                break

    return errors


def parse_sewer_topology(
    points_gdf: gpd.GeoDataFrame,
    lines_gdf: gpd.GeoDataFrame | None,
    field_mapping: dict[str, Any],
    role_mapping: dict[str, Any],
) -> ParsedTopology:
    """Parse and validate sewer topology from user data.

    Format A (lines_gdf=None): points with downstream_id, auto-generate lines.
    Format B (lines_gdf given): points + lines with from_node/to_node.

    Raises TopologyValidationError with structured report on invalid data.
    """
    role_lookup = _invert_role_mapping(role_mapping)
    nodes = _parse_nodes(points_gdf, field_mapping, role_lookup)

    if lines_gdf is None:
        edges = _generate_edges_from_downstream(nodes, points_gdf, field_mapping)
        source_format = "points_only"
    else:
        edges = _parse_edges_from_lines(nodes, lines_gdf, field_mapping)
        source_format = "points_and_lines"

    errors = _validate_topology(nodes, edges)
    if errors:
        raise TopologyValidationError(errors)

    return ParsedTopology(
        nodes=nodes,
        edges=edges,
        source_format=source_format,
    )
