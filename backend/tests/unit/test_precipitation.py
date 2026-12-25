"""
The bound of the design rainfall depth a user enters (core/precipitation.py; ADR-099).

Hydrograf holds no precipitation data: the user gives the depth P for a duration D, and
a depth above the envelope of the world's greatest observed point rainfalls of that
duration, P = 422 · D^0.475 mm with D in hours (Jennings 1950), is a slip of units that
``HydrographRequest`` refuses (``tests/unit/test_hydrograph_inputs.py``).
"""

import pytest

from core.precipitation import record_envelope_mm


@pytest.mark.parametrize(
    ("duration_min", "envelope_mm"),
    [
        (1, 60.4),
        (5, 129.6),
        (60, 422.0),
        (1440, 1909.5),
    ],
    ids=["1-min", "5-min", "1-h", "24-h"],
)
def test_envelope_is_jennings_curve_of_the_greatest_point_rainfalls(
    duration_min, envelope_mm
):
    assert record_envelope_mm(duration_min) == pytest.approx(envelope_mm, abs=0.05)
