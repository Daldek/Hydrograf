"""
The bounds of the design rainfall a user enters (ADR-099).

Hydrograf holds no precipitation data: the design storm of a hydrograph is a depth P
[mm] for a duration D that the user gives, distributed by a hyetograph. The depth is
bounded by the envelope of the world's greatest observed point rainfalls, so that a
slip of units (a depth in centimetres, an intensity in mm/h, a duration in hours) is
refused instead of computed; design depths in Poland lie far below it (the greatest
observed daily total there is about 300 mm, the envelope gives 1909 mm for 24 h).
"""

from typing import Final

from core.messages import MESSAGES, render

# The longest design storm [min]: 72 h
MAX_DURATION_MIN: Final = 4320.0

# The envelope of the world's greatest observed point rainfalls, P = 422 · D^0.475 with
# P in mm and D in hours (Jennings 1950): 422 mm for 1 h, about 130 mm for 5 min
RECORD_ENVELOPE_MM: Final = 422.0
RECORD_ENVELOPE_EXPONENT: Final = 0.475


def record_envelope_mm(duration_min: float) -> float:
    """Return the envelope of the world's greatest point rainfalls for a duration.

    Parameters
    ----------
    duration_min : float
        Duration of the rainfall [min], > 0.

    Returns
    -------
    float
        The greatest depth [mm] the envelope admits for the duration.
    """
    return RECORD_ENVELOPE_MM * float((duration_min / 60.0) ** RECORD_ENVELOPE_EXPONENT)


def record_depth_error(depth_mm: float, duration_min: float) -> str | None:
    """Return why a design depth is no rainfall, in Polish; None when it can be one.

    Parameters
    ----------
    depth_mm : float
        Depth the user gives [mm].
    duration_min : float
        Duration of the rainfall [min], > 0.
    """
    limit_mm = record_envelope_mm(duration_min)
    if depth_mm <= limit_mm:
        return None
    depth, duration = (f"{v:g}".replace(".", ",") for v in (depth_mm, duration_min))
    message = MESSAGES["storm_depth_not_rain"]
    return render(
        f"{message.pl} {message.hint_pl}",
        {
            "precipitation_mm": depth,
            "duration_min": duration,
            "limit_mm": round(limit_mm),
        },
    )
