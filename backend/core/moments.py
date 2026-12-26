"""Moments as Hydrograf writes them: RFC 3339 in UTC with ``Z`` (Nogat DAT-3.1)."""

from datetime import UTC, datetime


def rfc3339(moment: datetime) -> str:
    """Return a moment that knows its zone as ``2026-12-24T10:15:00Z``."""
    text = moment.astimezone(UTC).isoformat(timespec="seconds")
    return text.replace("+00:00", "Z")
