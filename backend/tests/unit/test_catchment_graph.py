"""Unit tests for core.catchment_graph module."""

import threading
from types import SimpleNamespace
from unittest.mock import MagicMock

import numpy as np
import pytest
from scipy import sparse

import core.catchment_graph as cg_module
from core.catchment_graph import (
    CatchmentGraph,
    catchment_graph_loading,
    get_catchment_graph,
    hypsometric_curve,
    loaded_catchment_graph,
    wait_for_catchment_graph,
)


@pytest.fixture
def small_graph():
    """
    Build a small hand-crafted catchment graph for testing.

    Graph structure (threshold=10000):
        1 → 3
        2 → 3
        3 → 4
        4 (outlet, no downstream)

    4 catchments, each with pre-computed stats.
    """
    cg = CatchmentGraph()
    n = 4
    cg._n = n
    cg._loaded = True

    # Node 0: seg_idx=1, upstream of 3
    # Node 1: seg_idx=2, upstream of 3
    # Node 2: seg_idx=3, upstream of 4
    # Node 3: seg_idx=4, outlet
    cg._segment_idx = np.array([1, 2, 3, 4], dtype=np.int32)
    cg._threshold_m2 = np.array([10000, 10000, 10000, 10000], dtype=np.int32)
    cg._area_km2 = np.array([5.0, 3.0, 8.0, 10.0], dtype=np.float32)
    cg._elev_min = np.array([150.0, 160.0, 140.0, 120.0], dtype=np.float32)
    cg._elev_max = np.array([200.0, 210.0, 195.0, 180.0], dtype=np.float32)
    cg._elev_mean = np.array([175.0, 185.0, 167.5, 150.0], dtype=np.float32)
    cg._slope_mean = np.array([5.0, 6.0, 4.0, 3.0], dtype=np.float32)
    cg._stream_length_km = np.array([2.0, 1.5, 3.0, 4.0], dtype=np.float32)
    cg._strahler = np.array([1, 1, 2, 3], dtype=np.int8)
    # Flow distance of the most remote cell of each sub-catchment to the global
    # outlet [m]: node 0 (headwater, far upstream) 12.5 km, node 1 (headwater,
    # tributary) 10.0 km, node 2 (mid-basin) 8.0 km, node 3 (outlet) 5.0 km
    cg._max_flow_dist_m = np.array([12500.0, 10000.0, 8000.0, 5000.0], dtype=np.float64)

    # Odleglosc spływu w PUNKCIE ujscia kazdej podzlewni (baza dla
    # hydraulic_length). Lancuch: node3 (globalne ujscie) -> 0 m;
    # node2 wpada do node3 -> 4000 m; nodes 0/1 wpadaja do node2 -> 7500 m.
    cg._outlet_flow_dist_m = np.array([7500.0, 7500.0, 4000.0, 0.0], dtype=np.float64)

    # Head of each node's longest flow path and its overland segment; the
    # upstream end of each node's stream segment (below the node's elev_max)
    cg._flow_path_head_elev_m = np.array([199.0, 208.0, 190.0, 178.0], np.float32)
    cg._overland_length_m = np.array([300.0, 250.0, 200.0, 150.0], np.float32)
    cg._overland_drop_m = np.array([30.0, 25.0, 10.0, 0.0], np.float32)
    cg._stream_head_elev_m = np.array([180.0, 190.0, 150.0, 140.0], np.float32)

    # BDOT stream matching: nodes 0 and 2 are real streams
    cg._is_real_stream = np.array([True, False, True, False], dtype=np.bool_)
    cg._segment_length_km = np.array([1.8, 1.2, 2.5, 3.5], dtype=np.float64)

    # Histograms
    cg._histograms = [
        {"base_m": 150, "interval_m": 1, "counts": [10, 20, 30, 20, 10, 5, 3, 2]},
        {"base_m": 160, "interval_m": 1, "counts": [5, 15, 25, 15, 5]},
        {"base_m": 140, "interval_m": 1, "counts": [8, 12, 18, 22, 18, 12, 8]},
        {
            "base_m": 120,
            "interval_m": 1,
            "counts": [3, 5, 10, 15, 20, 25, 20, 15, 10, 5, 3],
        },
    ]

    # Lookup
    cg._lookup = {
        (10000, 1): 0,
        (10000, 2): 1,
        (10000, 3): 2,
        (10000, 4): 3,
    }

    # Upstream adjacency: adj[downstream, upstream] = 1
    # 1→3: edge (0, 2), 2→3: edge (1, 2), 3→4: edge (2, 3)
    row = np.array([2, 2, 3], dtype=np.int32)
    col = np.array([0, 1, 2], dtype=np.int32)
    data = np.ones(3, dtype=np.int8)
    cg._upstream_adj = sparse.csr_matrix(
        (data, (row, col)),
        shape=(n, n),
        dtype=np.int8,
    )

    return cg


class TestCatchmentGraphTraversal:
    """Tests for BFS traversal."""

    def test_traverse_from_outlet_finds_all(self, small_graph):
        """Traversal from outlet (node 3) should find all 4 nodes."""
        indices = small_graph.traverse_upstream(3)
        assert set(indices) == {0, 1, 2, 3}

    def test_traverse_from_middle_finds_upstream(self, small_graph):
        """Traversal from node 2 (seg_idx=3) should find nodes 0, 1, 2."""
        indices = small_graph.traverse_upstream(2)
        assert set(indices) == {0, 1, 2}

    def test_traverse_from_headwater_finds_self(self, small_graph):
        """Traversal from headwater (node 0) should find only itself."""
        indices = small_graph.traverse_upstream(0)
        assert set(indices) == {0}

    def test_upstream_tree_gives_each_node_the_node_below_it(self, small_graph):
        """Each node after the node it drains into; -1 below the start."""
        order, below = small_graph.upstream_tree(3)
        nodes = order.tolist()
        below_of = dict(zip(nodes, below.tolist(), strict=True))
        assert nodes[0] == 3
        assert sorted(nodes) == sorted(small_graph.traverse_upstream(3).tolist())
        assert below_of == {3: -1, 2: 3, 0: 2, 1: 2}
        position = {node: i for i, node in enumerate(nodes)}
        assert all(position[b] < position[n] for n, b in below_of.items() if b >= 0)

    def test_traverse_not_loaded_raises(self):
        """Traversal on unloaded graph should raise RuntimeError."""
        cg = CatchmentGraph()
        with pytest.raises(RuntimeError, match="not loaded"):
            cg.traverse_upstream(0)


def _branched_graph() -> CatchmentGraph:
    """
    Outlet 6 with a long and a short branch (segment_idx = node + 1):
        2 → 4 → 5 → 6   (node 1 → 3 → 4 → 5)
        1 → 3 → 6       (node 0 → 2 → 5)
    """
    cg = CatchmentGraph()
    n = 6
    cg._n = n
    cg._loaded = True
    cg._segment_idx = np.arange(1, n + 1, dtype=np.int32)
    # adj[downstream, upstream] = 1
    row = np.array([5, 4, 3, 5, 2], dtype=np.int32)
    col = np.array([4, 3, 1, 2, 0], dtype=np.int32)
    cg._upstream_adj = sparse.csr_matrix(
        (np.ones(len(row), dtype=np.int8), (row, col)),
        shape=(n, n),
        dtype=np.int8,
    )
    return cg


class TestUpstreamSegmentsByDepth:
    """Tests for upstream_segments_by_depth (preview order)."""

    def test_outlet_first_then_depths(self, small_graph):
        """From the outlet: outlet at depth 0, each link upstream adds one."""
        segments, depths = small_graph.upstream_segments_by_depth(3)
        assert segments[0] == 4
        assert dict(zip(segments, depths, strict=True)) == {4: 0, 3: 1, 1: 2, 2: 2}

    def test_covers_traverse_upstream(self, small_graph):
        """Same sub-catchments as traverse_upstream from a mid-basin node."""
        segments, _ = small_graph.upstream_segments_by_depth(2)
        expected = small_graph.get_segment_indices(
            small_graph.traverse_upstream(2),
            10000,
        )
        assert sorted(segments) == sorted(expected)

    def test_depth_counts_links_on_each_branch(self):
        """Depth follows the links of each branch, not the BFS position."""
        segments, depths = _branched_graph().upstream_segments_by_depth(5)
        assert dict(zip(segments, depths, strict=True)) == {
            6: 0,
            5: 1,
            3: 1,
            4: 2,
            1: 2,
            2: 3,
        }
        assert depths == sorted(depths)

    def test_headwater_alone(self, small_graph):
        """A headwater sub-catchment is its own outlet at depth 0."""
        assert small_graph.upstream_segments_by_depth(0) == ([1], [0])

    def test_not_loaded_raises(self):
        """Unloaded graph should raise RuntimeError."""
        with pytest.raises(RuntimeError, match="not loaded"):
            CatchmentGraph().upstream_segments_by_depth(0)


class TestTraceDownstream:
    """Tests for trace_downstream (the path to the outlet of the network)."""

    def test_path_in_flow_order_ends_at_the_outlet(self):
        """Each node below the start once, in the order of the flow."""
        cg = _branched_graph()
        assert cg.trace_downstream(1).tolist() == [1, 3, 4, 5]
        assert cg.trace_downstream(0).tolist() == [0, 2, 5]

    def test_outlet_alone(self):
        """The outlet of the network drains into no other node."""
        assert _branched_graph().trace_downstream(5).tolist() == [5]

    def test_not_loaded_raises(self):
        """Unloaded graph should raise RuntimeError."""
        with pytest.raises(RuntimeError, match="not loaded"):
            CatchmentGraph().trace_downstream(0)


class TestCatchmentGraphSegmentIndices:
    """Tests for get_segment_indices."""

    def test_returns_correct_segment_idxs(self, small_graph):
        """Should return segment_idx values for matching threshold."""
        indices = np.array([0, 1, 2, 3])
        result = small_graph.get_segment_indices(indices, 10000)
        assert sorted(result) == [1, 2, 3, 4]

    def test_filters_by_threshold(self, small_graph):
        """Should return empty for non-existent threshold."""
        indices = np.array([0, 1, 2, 3])
        result = small_graph.get_segment_indices(indices, 99999)
        assert result == []


class TestCatchmentGraphAggregateStats:
    """Tests for aggregate_stats."""

    def test_total_area_sum(self, small_graph):
        """Area should be sum of individual catchments."""
        indices = np.array([0, 1, 2, 3])
        stats = small_graph.aggregate_stats(indices)
        assert stats["area_km2"] == pytest.approx(26.0, abs=0.01)

    def test_elevation_min_max(self, small_graph):
        """Elevation min/max should be global extremes."""
        indices = np.array([0, 1, 2, 3])
        stats = small_graph.aggregate_stats(indices)
        assert stats["elevation_min_m"] == pytest.approx(120.0)
        assert stats["elevation_max_m"] == pytest.approx(210.0)

    def test_weighted_mean_elevation(self, small_graph):
        """Mean elevation should be area-weighted."""
        indices = np.array([0, 1, 2, 3])
        stats = small_graph.aggregate_stats(indices)
        # (175*5 + 185*3 + 167.5*8 + 150*10) / 26 = 163.27 (approx)
        expected = (175 * 5 + 185 * 3 + 167.5 * 8 + 150 * 10) / 26
        assert stats["elevation_mean_m"] == pytest.approx(expected, abs=0.5)

    def test_max_strahler(self, small_graph):
        """Max Strahler should be max from BDOT real streams only."""
        indices = np.array([0, 1, 2, 3])
        stats = small_graph.aggregate_stats(indices)
        # Real streams: node 0 (strahler=1) and node 2 (strahler=2)
        # Node 3 (strahler=3) is NOT real → excluded
        assert stats["max_strahler_order"] == 2

    def test_max_strahler_no_bdot(self, small_graph):
        """Max Strahler is None when no BDOT real streams in subset."""
        # Nodes 1 and 3 have is_real_stream=False
        indices = np.array([1, 3])
        stats = small_graph.aggregate_stats(indices)
        assert stats["max_strahler_order"] is None

    def test_stream_length_sum(self, small_graph):
        """Stream length should be sum."""
        indices = np.array([0, 1, 2, 3])
        stats = small_graph.aggregate_stats(indices)
        assert stats["stream_length_km"] == pytest.approx(10.5, abs=0.01)

    def test_drainage_density_bdot(self, small_graph):
        """Drainage density is based on BDOT real streams only."""
        indices = np.array([0, 1, 2, 3])
        stats = small_graph.aggregate_stats(indices)
        # Real streams: nodes 0 (1.8 km) and 2 (2.5 km) = 4.3 km
        # Area: 26.0 km2
        expected_dd = 4.3 / 26.0
        assert stats["drainage_density_km_per_km2"] == pytest.approx(
            expected_dd,
            abs=0.01,
        )

    def test_stream_frequency_bdot(self, small_graph):
        """Stream frequency is based on BDOT real stream count."""
        indices = np.array([0, 1, 2, 3])
        stats = small_graph.aggregate_stats(indices)
        # Real streams: 2 segments, area: 26.0 km2
        expected_fs = 2 / 26.0
        assert stats["stream_frequency_per_km2"] == pytest.approx(
            expected_fs,
            abs=0.01,
        )

    def test_bdot_stream_fields(self, small_graph):
        """aggregate_stats returns bdot_stream_length_km and bdot_stream_count."""
        indices = np.array([0, 1, 2, 3])
        stats = small_graph.aggregate_stats(indices)
        assert stats["bdot_stream_length_km"] == pytest.approx(4.3, abs=0.01)
        assert stats["bdot_stream_count"] == 2

    def test_no_bdot_streams_returns_none(self):
        """Without real stream segments, drainage_density and frequency are None."""
        cg = CatchmentGraph()
        n = 2
        cg._n = n
        cg._loaded = True
        cg._segment_idx = np.array([1, 2], dtype=np.int32)
        cg._threshold_m2 = np.array([10000, 10000], dtype=np.int32)
        cg._area_km2 = np.array([5.0, 3.0], dtype=np.float32)
        cg._elev_min = np.array([150.0, 160.0], dtype=np.float32)
        cg._elev_max = np.array([200.0, 210.0], dtype=np.float32)
        cg._elev_mean = np.array([175.0, 185.0], dtype=np.float32)
        cg._slope_mean = np.array([5.0, 6.0], dtype=np.float32)
        cg._stream_length_km = np.array([2.0, 1.5], dtype=np.float32)
        cg._strahler = np.array([1, 1], dtype=np.int8)
        cg._max_flow_dist_m = np.array([12500.0, 10000.0], dtype=np.float64)
        cg._histograms = [None, None]
        cg._lookup = {(10000, 1): 0, (10000, 2): 1}
        cg._upstream_adj = sparse.csr_matrix((n, n), dtype=np.int8)
        # No real streams
        cg._is_real_stream = np.array([False, False], dtype=np.bool_)
        cg._segment_length_km = np.array([1.5, 1.0], dtype=np.float64)

        indices = np.array([0, 1])
        stats = cg.aggregate_stats(indices)
        # bdot_stream_km = 0, so density = 0/8 = 0 (not None — area > 0)
        assert stats["drainage_density_km_per_km2"] == pytest.approx(0.0)
        assert stats["stream_frequency_per_km2"] == pytest.approx(0.0)
        assert stats["bdot_stream_length_km"] == pytest.approx(0.0)
        assert stats["bdot_stream_count"] == 0
        assert stats["max_strahler_order"] is None

    def test_partial_traversal_stats(self, small_graph):
        """Stats for partial traversal (only headwaters)."""
        indices = np.array([0, 1])
        stats = small_graph.aggregate_stats(indices)
        assert stats["area_km2"] == pytest.approx(8.0, abs=0.01)
        assert stats["elevation_min_m"] == pytest.approx(150.0)
        assert stats["elevation_max_m"] == pytest.approx(210.0)


class TestCatchmentGraphHypsometric:
    """Tests for aggregate_hypsometric."""

    def test_returns_curve(self, small_graph):
        """Should return a list of hypsometric points."""
        indices = np.array([0, 1, 2, 3])
        curve = small_graph.aggregate_hypsometric(indices)
        assert len(curve) > 0
        # First point: relative_height=0, relative_area should be ~1.0
        assert curve[0]["relative_height"] == 0.0
        assert curve[0]["relative_area"] >= 0.9  # Nearly all area above min
        # Last point: relative_height=1, relative_area should be ~0.0
        assert curve[-1]["relative_height"] == 1.0
        assert curve[-1]["relative_area"] <= 0.1  # Little area above max

    def test_no_area_lies_above_the_highest_cell(self):
        """The curve ended at the share of the highest bin: 0.5 for these cells."""
        cells = {"base_m": 100, "interval_m": 1, "counts": [2, 1, 1]}

        curve = hypsometric_curve([cells], n_points=3)

        assert [point["relative_area"] for point in curve] == [1.0, 0.5, 0.25, 0.0]

    def test_empty_histograms(self):
        """Should return empty list when no histograms."""
        cg = CatchmentGraph()
        cg._loaded = True
        cg._histograms = [None, None]
        cg._n = 2
        curve = cg.aggregate_hypsometric(np.array([0, 1]))
        assert curve == []

    def test_single_node(self, small_graph):
        """Should work for a single node."""
        curve = small_graph.aggregate_hypsometric(np.array([0]))
        assert len(curve) > 0
        assert curve[0]["relative_height"] == 0.0


class TestCatchmentGraphFindAtPoint:
    """Tests for find_catchment_at_point."""

    def test_found(self, small_graph):
        """Should return internal index when ST_Contains finds a match."""
        mock_db = MagicMock()
        mock_result = MagicMock()
        mock_result.segment_idx = 3
        mock_db.execute.return_value.fetchone.return_value = mock_result

        idx = small_graph.find_catchment_at_point(
            500000.0,
            300000.0,
            10000,
            mock_db,
        )
        assert idx == 2  # (10000, 3) → internal index 2

    def test_not_found(self, small_graph):
        """Should raise ValueError when no catchment contains the point."""
        mock_db = MagicMock()
        mock_db.execute.return_value.fetchone.return_value = None

        with pytest.raises(ValueError, match="Nie znaleziono"):
            small_graph.find_catchment_at_point(
                500000.0,
                300000.0,
                10000,
                mock_db,
            )

    def test_not_loaded_raises(self):
        """Should raise RuntimeError if graph not loaded."""
        cg = CatchmentGraph()
        with pytest.raises(RuntimeError, match="not loaded"):
            cg.find_catchment_at_point(0, 0, 10000, MagicMock())


class TestLookupBySegmentIdx:
    """Tests for lookup_by_segment_idx."""

    def test_found(self, small_graph):
        """Known (threshold, segment_idx) returns correct internal index."""
        # (10000, 3) → internal index 2 based on fixture setup
        idx = small_graph.lookup_by_segment_idx(10000, 3)
        assert idx == 2

    def test_not_found_returns_none(self, small_graph):
        """Unknown segment_idx returns None."""
        idx = small_graph.lookup_by_segment_idx(10000, 999)
        assert idx is None

    def test_wrong_threshold_returns_none(self, small_graph):
        """Correct segment_idx but wrong threshold returns None."""
        idx = small_graph.lookup_by_segment_idx(99999, 3)
        assert idx is None

    def test_not_loaded_raises(self):
        """RuntimeError if graph not loaded."""
        cg = CatchmentGraph()
        with pytest.raises(RuntimeError, match="not loaded"):
            cg.lookup_by_segment_idx(10000, 1)


class TestTraceMainChannel:
    """Tests for trace_main_channel."""

    def test_main_channel_from_outlet(self, small_graph):
        """Main channel from outlet (node 3) follows highest Strahler upstream.

        Graph: 0(s=1,len=2.0) -> 2(s=2,len=3.0) -> 3(s=3,len=4.0, outlet)
               1(s=1,len=1.5) -> 2

        Path should be [3, 2, 0]: at node 2 choose node 0 (strahler=1, len=2.0)
        over node 1 (strahler=1, len=1.5) by stream_length tie-breaker.
        """
        upstream = small_graph.traverse_upstream(3)
        result = small_graph.trace_main_channel(3, upstream)

        assert result["main_channel_nodes"] == [3, 2, 0]
        assert result["main_channel_length_km"] == pytest.approx(9.0, abs=0.01)
        # Slope from the source of node 0 (180 m), not its elev_max (200 m):
        # (180 - elev_min[3]) / (9.0 * 1000)
        expected_slope = (180.0 - 120.0) / (9.0 * 1000)
        assert result["main_channel_slope_m_per_m"] == pytest.approx(
            expected_slope, abs=1e-6
        )

    def test_main_channel_shorter_than_total(self, small_graph):
        """Main channel length should be less than total network length."""
        upstream = small_graph.traverse_upstream(3)
        result = small_graph.trace_main_channel(3, upstream)
        stats = small_graph.aggregate_stats(upstream)

        assert result["main_channel_length_km"] < stats["stream_length_km"]

    def test_main_channel_single_node(self, small_graph):
        """Headwater node (no upstream): path is just [node], length = own stream."""
        upstream = np.array([0])
        result = small_graph.trace_main_channel(0, upstream)

        assert result["main_channel_nodes"] == [0]
        assert result["main_channel_length_km"] == pytest.approx(2.0, abs=0.01)

    def test_main_channel_partial(self, small_graph):
        """Trace from node 2 with upstream [0, 1, 2]: path [2, 0], length=5.0."""
        upstream = small_graph.traverse_upstream(2)
        result = small_graph.trace_main_channel(2, upstream)

        assert result["main_channel_nodes"] == [2, 0]
        assert result["main_channel_length_km"] == pytest.approx(5.0, abs=0.01)
        # Slope = (source of node 0 - elev_min[2]) / (5.0 * 1000) = (180-140)/5000
        expected_slope = (180.0 - 140.0) / (5.0 * 1000)
        assert result["main_channel_slope_m_per_m"] == pytest.approx(
            expected_slope, abs=1e-6
        )

    def test_no_source_elevation_gives_no_slope(self, small_graph):
        """A head node without the elevation of its source has no slope (not 0)."""
        small_graph._stream_head_elev_m[0] = np.nan
        upstream = small_graph.traverse_upstream(3)

        result = small_graph.trace_main_channel(3, upstream)

        assert result["main_channel_length_km"] == pytest.approx(9.0, abs=0.01)
        assert result["main_channel_slope_m_per_m"] is None

    def test_a_source_not_above_the_outlet_gives_no_slope(self, small_graph):
        small_graph._stream_head_elev_m[0] = 120.0  # the outlet's elevation
        upstream = small_graph.traverse_upstream(3)

        result = small_graph.trace_main_channel(3, upstream)

        assert result["main_channel_slope_m_per_m"] is None

    def test_main_channel_not_loaded_raises(self):
        """RuntimeError if graph not loaded."""
        cg = CatchmentGraph()
        with pytest.raises(RuntimeError, match="not loaded"):
            cg.trace_main_channel(0, np.array([0]))

    def test_prefers_real_stream_branch_at_same_strahler(self):
        """At equal Strahler, should prefer is_real_stream=True branch."""
        # Graph: node 0 (real) and node 1 (not real) both upstream of node 2 (outlet)
        # Both have same Strahler=1 and same stream_length.
        # Branch selection should prefer node 0 (real).
        cg = CatchmentGraph()
        n = 3
        cg._n = n
        cg._loaded = True
        cg._segment_idx = np.array([1, 2, 3], dtype=np.int32)
        cg._threshold_m2 = np.array([10000, 10000, 10000], dtype=np.int32)
        cg._area_km2 = np.array([2.0, 2.0, 5.0], dtype=np.float32)
        cg._elev_min = np.array([200.0, 200.0, 100.0], dtype=np.float32)
        cg._elev_max = np.array([250.0, 250.0, 150.0], dtype=np.float32)
        cg._elev_mean = np.array([225.0, 225.0, 125.0], dtype=np.float32)
        cg._slope_mean = np.array([5.0, 5.0, 3.0], dtype=np.float32)
        cg._stream_length_km = np.array([2.0, 2.0, 3.0], dtype=np.float32)
        cg._strahler = np.array([1, 1, 2], dtype=np.int8)
        cg._max_flow_dist_m = np.array([10000.0, 10000.0, 5000.0], dtype=np.float64)
        cg._histograms = [None] * n
        cg._is_real_stream = np.array([True, False, True], dtype=np.bool_)
        cg._segment_length_km = np.array([2.0, 2.0, 3.0], dtype=np.float64)
        cg._lookup = {(10000, 1): 0, (10000, 2): 1, (10000, 3): 2}

        # Upstream adjacency: 0->2, 1->2
        row = np.array([2, 2], dtype=np.int32)
        col = np.array([0, 1], dtype=np.int32)
        data = np.ones(2, dtype=np.int8)
        cg._upstream_adj = sparse.csr_matrix(
            (data, (row, col)), shape=(n, n), dtype=np.int8
        )

        upstream = cg.traverse_upstream(2)
        result = cg.trace_main_channel(2, upstream)

        # Should choose node 0 (real) over node 1 (not real) at same Strahler
        assert result["main_channel_nodes"] == [2, 0]


class TestContiguousRealChannel:
    """real_channel_length_km counts the contiguous real channel from the outlet.

    A gap tolerance applies.

    The DEM flow-path can run between two parallel BDOT channels (e.g. drainage
    ditches) whose buffers alternate coverage, producing a fragmented pattern:
    real -> not-real -> real -> not-real -> real.

    The model allows up to MAX_GAP=2 consecutive non-real segments before breaking
    the contiguous chain.  This accounts for bends/meanders where the DEM flow-path
    briefly deviates from the BDOT channel.
    """

    @staticmethod
    def _build_linear_graph(n, is_real, seg_lengths_km):
        """Build a linear chain graph: 0 <- 1 <- 2 <- ... <- n-1.

        Node 0 is the outlet.  Returns (cg, upstream_indices).
        """
        cg = CatchmentGraph()
        cg._n = n
        cg._loaded = True
        cg._segment_idx = np.arange(1, n + 1, dtype=np.int32)
        cg._threshold_m2 = np.full(n, 10000, dtype=np.int32)
        cg._area_km2 = np.full(n, 1.0, dtype=np.float32)
        cg._elev_min = np.arange(100, 100 + n * 10, 10, dtype=np.float32)[::-1]
        cg._elev_max = cg._elev_min + 10.0
        cg._elev_mean = cg._elev_min + 5.0
        cg._slope_mean = np.full(n, 3.0, dtype=np.float32)
        cg._stream_length_km = np.array(seg_lengths_km, dtype=np.float32)
        cg._strahler = np.ones(n, dtype=np.int8)
        cg._histograms = [None] * n

        cg._is_real_stream = np.array(is_real, dtype=np.bool_)
        cg._segment_length_km = np.array(seg_lengths_km, dtype=np.float64)

        cg._lookup = {(10000, i + 1): i for i in range(n)}

        # Linear chain: node i+1 drains into node i
        if n > 1:
            rows = np.arange(0, n - 1, dtype=np.int32)
            cols = np.arange(1, n, dtype=np.int32)
            data = np.ones(n - 1, dtype=np.int8)
            cg._upstream_adj = sparse.csr_matrix(
                (data, (rows, cols)), shape=(n, n), dtype=np.int8
            )
        else:
            cg._upstream_adj = sparse.csr_matrix((n, n), dtype=np.int8)

        upstream = cg.traverse_upstream(0)
        return cg, upstream

    def test_single_gap_tolerated(self):
        """Pattern real-real-FALSE-real: all 4 counted (1 gap <= MAX_GAP=2)."""
        #                  outlet                     head
        # Node:              0      1      2      3
        # is_real:          True   True   False  True
        # seg_length_km:    0.5    0.3    0.4    0.6
        cg, upstream = self._build_linear_graph(
            n=4,
            is_real=[True, True, False, True],
            seg_lengths_km=[0.5, 0.3, 0.4, 0.6],
        )
        result = cg.trace_main_channel(0, upstream)
        # 1 gap tolerated: 0.5 + 0.3 + 0.4 + 0.6 = 1.8
        assert result["real_channel_length_km"] == pytest.approx(1.8, abs=0.001)

    def test_three_consecutive_gaps_stops(self):
        """Pattern real-real-FALSE-FALSE-FALSE-real: stops at 3rd gap (> MAX_GAP=2)."""
        #                  outlet                                 head
        # Node:              0      1      2      3      4      5
        # is_real:          True   True   False  False  False  True
        # seg_length_km:    0.5    0.3    0.4    0.2    0.3    0.6
        cg, upstream = self._build_linear_graph(
            n=6,
            is_real=[True, True, False, False, False, True],
            seg_lengths_km=[0.5, 0.3, 0.4, 0.2, 0.3, 0.6],
        )
        result = cg.trace_main_channel(0, upstream)
        # 3 gaps > MAX_GAP=2: stop after node 1. Only 0.5 + 0.3 = 0.8
        assert result["real_channel_length_km"] == pytest.approx(0.8, abs=0.001)

    def test_two_consecutive_gaps_tolerated(self):
        """Pattern real-FALSE-FALSE-real-real: all 5 counted (2 gaps = MAX_GAP)."""
        #                  outlet                          head
        # Node:              0      1      2      3      4
        # is_real:          True   False  False  True   True
        # seg_length_km:    0.5    0.2    0.3    0.4    0.6
        cg, upstream = self._build_linear_graph(
            n=5,
            is_real=[True, False, False, True, True],
            seg_lengths_km=[0.5, 0.2, 0.3, 0.4, 0.6],
        )
        result = cg.trace_main_channel(0, upstream)
        # 2 gaps = MAX_GAP, tolerated: 0.5 + 0.2 + 0.3 + 0.4 + 0.6 = 2.0
        assert result["real_channel_length_km"] == pytest.approx(2.0, abs=0.001)

    def test_all_real_gives_full_length(self):
        """All segments real -> real_channel = full channel length."""
        cg, upstream = self._build_linear_graph(
            n=3,
            is_real=[True, True, True],
            seg_lengths_km=[1.0, 0.5, 0.7],
        )
        result = cg.trace_main_channel(0, upstream)
        assert result["real_channel_length_km"] == pytest.approx(2.2, abs=0.001)

    def test_first_segment_not_real_gives_zero(self):
        """If outlet segment is not real -> real_channel = 0."""
        cg, upstream = self._build_linear_graph(
            n=3,
            is_real=[False, True, True],
            seg_lengths_km=[1.0, 0.5, 0.7],
        )
        result = cg.trace_main_channel(0, upstream)
        assert result["real_channel_length_km"] == pytest.approx(0.0, abs=0.001)

    def test_alternating_pattern_bridges_single_gaps(self):
        """Pattern real-FALSE-real-FALSE-real counts all (each gap 1 <= MAX_GAP=2)."""
        cg, upstream = self._build_linear_graph(
            n=5,
            is_real=[True, False, True, False, True],
            seg_lengths_km=[0.3, 0.2, 0.4, 0.1, 0.5],
        )
        result = cg.trace_main_channel(0, upstream)
        # Each gap is only 1 segment, reset by next real: 0.3+0.2+0.4+0.1+0.5 = 1.5
        assert result["real_channel_length_km"] == pytest.approx(1.5, abs=0.001)

    def test_all_not_real_gives_zero(self):
        """All segments not real -> real_channel = 0."""
        cg, upstream = self._build_linear_graph(
            n=3,
            is_real=[False, False, False],
            seg_lengths_km=[1.0, 0.5, 0.7],
        )
        result = cg.trace_main_channel(0, upstream)
        assert result["real_channel_length_km"] == pytest.approx(0.0, abs=0.001)

    def test_single_node_real(self):
        """Single real node -> real_channel = its length."""
        cg, upstream = self._build_linear_graph(
            n=1,
            is_real=[True],
            seg_lengths_km=[1.5],
        )
        result = cg.trace_main_channel(0, upstream)
        assert result["real_channel_length_km"] == pytest.approx(1.5, abs=0.001)

    def test_single_node_not_real(self):
        """Single non-real node -> real_channel = 0."""
        cg, upstream = self._build_linear_graph(
            n=1,
            is_real=[False],
            seg_lengths_km=[1.5],
        )
        result = cg.trace_main_channel(0, upstream)
        assert result["real_channel_length_km"] == pytest.approx(0.0, abs=0.001)


class TestGetCatchmentGraphThreadSafety:
    """Tests for get_catchment_graph() singleton thread safety (CR7)."""

    def test_returns_same_instance(self):
        """Concurrent calls return the same CatchmentGraph instance."""
        cg_module._catchment_graph = None
        instances = []

        def get_instance():
            instances.append(cg_module.get_catchment_graph())

        threads = [threading.Thread(target=get_instance) for _ in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert len(instances) == 10
        assert all(inst is instances[0] for inst in instances)
        cg_module._catchment_graph = None


class TestLoadedCatchmentGraph:
    """The graph of the network in the database, loaded in a thread (E5b-01)."""

    @pytest.fixture
    def network(self, monkeypatch):
        """The version the database reports and a fake CatchmentGraph.load.

        A load waits while ``release`` is clear (it is set at first), then fails,
        finds the network empty or loads it; ``loads`` lists the graphs it loaded.
        """
        state = SimpleNamespace(
            version=(1, 10, 2, 20),
            loads=[],
            fail=False,
            empty=False,
            release=threading.Event(),
        )
        state.release.set()

        def load(graph, db):
            state.release.wait(timeout=10)
            if state.fail:
                raise RuntimeError("stream_catchments changed during the load")
            state.loads.append(graph)
            graph._loaded = not state.empty

        monkeypatch.setattr(cg_module, "_catchment_graph", None)
        monkeypatch.setattr(cg_module, "_loader", None)
        monkeypatch.setattr(cg_module, "network_version", lambda db: state.version)
        monkeypatch.setattr(CatchmentGraph, "load", load)
        yield state
        state.release.set()
        wait_for_catchment_graph(timeout_s=10)

    def test_a_request_starts_the_load_and_does_not_wait_for_it(self, network):
        network.release.clear()

        assert loaded_catchment_graph(MagicMock()) is None
        assert catchment_graph_loading()
        assert wait_for_catchment_graph(timeout_s=0.01) is None

        network.release.set()
        graph = wait_for_catchment_graph(timeout_s=10)

        assert graph is not None and graph.network_version == (1, 10, 2, 20)
        assert loaded_catchment_graph(MagicMock()) is graph
        assert network.loads == [graph]
        assert not catchment_graph_loading()

    def test_a_changed_network_has_no_graph_until_its_own_is_loaded(self, network):
        loaded_catchment_graph(MagicMock())
        old = wait_for_catchment_graph(timeout_s=10)
        network.version = (1, 99, 2, 20)  # a run published new sub-catchments
        network.release.clear()

        # Not the old graph: the database no longer holds its network
        assert loaded_catchment_graph(MagicMock()) is None
        network.release.set()
        new = wait_for_catchment_graph(timeout_s=10)

        assert new is not old and new.network_version == (1, 99, 2, 20)
        assert loaded_catchment_graph(MagicMock()) is new
        # A request that took the old graph keeps it whole
        assert old.loaded

    def test_a_failed_load_leaves_no_graph_and_the_next_request_loads_again(
        self, network
    ):
        loaded_catchment_graph(MagicMock())
        wait_for_catchment_graph(timeout_s=10)
        network.version = (3, 0, 4, 0)
        network.fail = True

        assert loaded_catchment_graph(MagicMock()) is None
        assert wait_for_catchment_graph(timeout_s=10) is None
        assert not get_catchment_graph().loaded

        network.fail = False
        assert loaded_catchment_graph(MagicMock()) is None
        assert wait_for_catchment_graph(timeout_s=10).network_version == (3, 0, 4, 0)

    def test_an_empty_network_has_no_graph_and_is_not_loaded_again(self, network):
        network.empty = True
        loaded_catchment_graph(MagicMock())
        assert wait_for_catchment_graph(timeout_s=10) is None

        assert loaded_catchment_graph(MagicMock()) is None
        wait_for_catchment_graph(timeout_s=10)
        assert len(network.loads) == 1

    def test_concurrent_requests_start_one_load_and_none_waits(self, network):
        network.release.clear()
        start = threading.Barrier(8)
        graphs = []

        def request():
            start.wait()
            graphs.append(loaded_catchment_graph(MagicMock()))

        threads = [threading.Thread(target=request) for _ in range(8)]
        for thread in threads:
            thread.start()
        for thread in threads:
            thread.join()
        network.release.set()
        graph = wait_for_catchment_graph(timeout_s=10)

        assert graphs == [None] * 8
        assert network.loads == [graph]

    def test_a_change_during_a_load_is_loaded_after_it(self, network):
        network.release.clear()
        loaded_catchment_graph(MagicMock())
        network.version = (1, 11, 2, 20)  # the publication goes on

        assert loaded_catchment_graph(MagicMock()) is None
        network.release.set()
        first = wait_for_catchment_graph(timeout_s=10)
        # One load at a time: that of the version the first request read
        assert first.network_version == (1, 10, 2, 20)
        assert len(network.loads) == 1

        assert loaded_catchment_graph(MagicMock()) is None
        second = wait_for_catchment_graph(timeout_s=10)
        assert second.network_version == (1, 11, 2, 20)
        assert loaded_catchment_graph(MagicMock()) is second


class TestGetSegmentIdx:
    """Tests for public get_segment_idx() accessor (CR6)."""

    def test_returns_correct_segment_idx(self, small_graph):
        assert small_graph.get_segment_idx(0) == 1
        assert small_graph.get_segment_idx(1) == 2
        assert small_graph.get_segment_idx(2) == 3
        assert small_graph.get_segment_idx(3) == 4

    def test_returns_int(self, small_graph):
        result = small_graph.get_segment_idx(0)
        assert isinstance(result, int)

    def test_raises_when_not_loaded(self):
        import pytest

        from core.catchment_graph import CatchmentGraph

        cg = CatchmentGraph()
        with pytest.raises(RuntimeError, match="not loaded"):
            cg.get_segment_idx(0)


class TestCoarserAtOutlets:
    """A sub-catchment of a coarser threshold ends where one of the finer ends."""

    @staticmethod
    def two_thresholds(fine_keys, coarse_keys):
        """Nodes of 1 ha, then of 10 ha, by their (outlet flow distance, area)."""
        keys = list(fine_keys) + list(coarse_keys)
        cg = CatchmentGraph()
        cg._n = len(keys)
        cg._threshold_m2 = np.array(
            [10000] * len(fine_keys) + [100000] * len(coarse_keys), dtype=np.int32
        )
        cg._outlet_flow_dist_m = np.array([k[0] for k in keys], dtype=np.float64)
        cg._upstream_area_km2 = np.array([k[1] for k in keys], dtype=np.float64)
        cg._loaded = True
        return cg

    def test_each_coarser_node_is_found_at_the_node_that_ends_at_its_outlet(self):
        cg = self.two_thresholds(
            [(7500.0, 5.0), (7500.0, 3.0), (4000.0, 16.0), (0.0, 26.0)],
            [(4000.0, 16.0), (0.0, 26.0)],
        )

        at_outlets = cg.coarser_at_outlets(10000)

        assert list(at_outlets) == [100000]
        assert at_outlets[100000].tolist() == [-1, -1, 4, 5, -1, -1]

    def test_values_that_two_nodes_share_match_neither(self):
        cg = self.two_thresholds(
            [(7500.0, 5.0), (7500.0, 5.0), (0.0, 26.0)],
            [(7500.0, 5.0), (0.0, 26.0)],
        )

        assert cg.coarser_at_outlets(10000)[100000].tolist() == [-1, -1, 4, -1, -1]

    def test_a_node_without_its_flow_distance_matches_nothing(self):
        cg = self.two_thresholds([(np.nan, 5.0), (0.0, 26.0)], [(np.nan, 5.0)])

        assert cg.coarser_at_outlets(10000)[100000].tolist() == [-1, -1, -1]


class TestHydraulicLength:
    """Tests for hydraulic_length_km in aggregate_stats.

    Semantyka po naprawie (feedback #11): dlugosc hydrauliczna zlewni =
    (max(max_flow_dist_m) - outlet_flow_dist_m[wezel ujsciowy]) / 1000.
    """

    def test_full_watershed(self, small_graph):
        """Pelna zlewnia: max(12500) - outlet_dist node3 (0 m) = 12.5 km."""
        indices = np.array([0, 1, 2, 3])
        stats = small_graph.aggregate_stats(indices, outlet_idx=3)
        assert stats["hydraulic_length_km"] == pytest.approx(12.5, abs=0.01)

    def test_partial_watershed_mid_basin(self, small_graph):
        """Zlewnia do wezla 2: max(12500) - outlet_dist node2 (4000 m) = 8.5 km."""
        indices = np.array([0, 1, 2])
        stats = small_graph.aggregate_stats(indices, outlet_idx=2)
        assert stats["hydraulic_length_km"] == pytest.approx(8.5, abs=0.01)

    def test_single_outlet_subcatchment(self, small_graph):
        """Podzlewnia ujsciowa: 5000 - 0 = 5.0 km."""
        indices = np.array([3])
        stats = small_graph.aggregate_stats(indices, outlet_idx=3)
        assert stats["hydraulic_length_km"] == pytest.approx(5.0, abs=0.01)

    def test_single_headwater_uses_own_outlet(self, small_graph):
        """REGRESJA feedback #11: zlewnia zrodliskowa (n_upstream == 1).

        Stary kod zwracal absolutne 12.5 km (fallback); poprawnie:
        (12500 - 7500) / 1000 = 5.0 km wewnatrz podzlewni.
        """
        indices = np.array([0])
        stats = small_graph.aggregate_stats(indices, outlet_idx=0)
        assert stats["hydraulic_length_km"] == pytest.approx(5.0, abs=0.01)

    def test_all_single_nodes_positive(self, small_graph):
        """Kazdy wezel osobno: dodatnia dlugosc wewnetrzna."""
        expected = {0: 5.0, 1: 2.5, 2: 4.0, 3: 5.0}
        for node_idx, exp in expected.items():
            stats = small_graph.aggregate_stats(
                np.array([node_idx]), outlet_idx=node_idx
            )
            assert stats["hydraulic_length_km"] == pytest.approx(exp, abs=0.01)
            assert stats["hydraulic_length_km"] > 0

    def test_missing_outlet_dist_falls_back_without_inflation(self, small_graph):
        """NaN baseline -> fallback max_flow_dist_m[outlet] (nigdy nie zawyza)."""
        small_graph._outlet_flow_dist_m = np.full(4, np.nan, dtype=np.float64)
        stats = small_graph.aggregate_stats(np.array([0]), outlet_idx=0)
        assert stats["hydraulic_length_km"] == pytest.approx(0.0, abs=0.01)

    def test_no_outlet_idx_returns_none(self, small_graph):
        """Bez outlet_idx nie da sie policzyc poprawnie -> None."""
        stats = small_graph.aggregate_stats(np.array([0, 1, 2, 3]))
        assert stats["hydraulic_length_km"] is None

    def test_hydraulic_length_ge_channel_length(self, small_graph):
        """Hydraulic length >= main channel length (includes overland flow)."""
        upstream = small_graph.traverse_upstream(3)
        stats = small_graph.aggregate_stats(upstream, outlet_idx=3)
        main_ch = small_graph.trace_main_channel(3, upstream)
        assert stats["hydraulic_length_km"] >= main_ch["main_channel_length_km"]

    def test_nan_handling(self):
        """Without max_flow_dist_m loaded and without outlet_idx, return None."""
        cg = CatchmentGraph()
        n = 2
        cg._n = n
        cg._loaded = True
        cg._segment_idx = np.array([1, 2], dtype=np.int32)
        cg._threshold_m2 = np.array([10000, 10000], dtype=np.int32)
        cg._area_km2 = np.array([5.0, 3.0], dtype=np.float32)
        cg._elev_min = np.full(n, np.nan, dtype=np.float32)
        cg._elev_max = np.full(n, np.nan, dtype=np.float32)
        cg._elev_mean = np.full(n, np.nan, dtype=np.float32)
        cg._slope_mean = np.full(n, np.nan, dtype=np.float32)
        cg._stream_length_km = np.full(n, np.nan, dtype=np.float32)
        cg._strahler = np.zeros(n, dtype=np.int8)
        cg._upstream_adj = sparse.csr_matrix((n, n), dtype=np.int8)

        stats = cg.aggregate_stats(np.array([0, 1]))
        assert stats["hydraulic_length_km"] is None
        assert stats["flow_path_head_elevation_m"] is None
        assert stats["overland_length_km"] is None
        assert stats["overland_slope_m_per_m"] is None


class TestFlowPathHead:
    """The head of the longest flow path and its overland segment in aggregate_stats.

    They belong to the node of the largest max_flow_dist_m, the node whose
    farthest cell starts hydraulic_length_km.
    """

    def test_full_watershed_takes_the_farthest_node(self, small_graph):
        stats = small_graph.aggregate_stats(np.array([0, 1, 2, 3]), outlet_idx=3)

        # Node 0: max_flow_dist 12500 m, head 199 m, 300 m overland dropping 30 m
        assert stats["flow_path_head_elevation_m"] == pytest.approx(199.0)
        assert stats["overland_length_km"] == pytest.approx(0.3)
        assert stats["overland_slope_m_per_m"] == pytest.approx(0.1)

    def test_partial_watershed_takes_its_own_farthest_node(self, small_graph):
        stats = small_graph.aggregate_stats(np.array([1, 2]), outlet_idx=2)

        assert stats["flow_path_head_elevation_m"] == pytest.approx(208.0)
        assert stats["overland_length_km"] == pytest.approx(0.25)
        assert stats["overland_slope_m_per_m"] == pytest.approx(0.1)

    def test_no_drop_gives_a_length_without_a_slope(self, small_graph):
        stats = small_graph.aggregate_stats(np.array([3]), outlet_idx=3)

        assert stats["overland_length_km"] == pytest.approx(0.15)
        assert stats["overland_slope_m_per_m"] is None

    def test_unmeasured_values_stay_empty(self, small_graph):
        small_graph._flow_path_head_elev_m[0] = np.nan
        small_graph._overland_length_m[0] = np.nan

        stats = small_graph.aggregate_stats(np.array([0, 1, 2, 3]), outlet_idx=3)

        # Node 0 stays the head: the values of another node are no substitute
        assert stats["flow_path_head_elevation_m"] is None
        assert stats["overland_length_km"] is None
        assert stats["overland_slope_m_per_m"] is None
