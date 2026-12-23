"""Contract: the committed interface snapshot is fresh (Nogat AGI-4.5).

``interface/`` is generated from Hydrograf itself by ``scripts.generate_interface``
with Nogat's reference module ``scripts/nogat_interface.py``; this test fails while it
differs, naming the files: write it again with
``cd backend && uv run python -m scripts.generate_interface``.
"""

from scripts import generate_interface


def test_interface_snapshot_is_fresh():
    stale = generate_interface.stale()

    assert stale == [], (
        f"interface/ is stale: {', '.join(stale)}; run `{generate_interface.COMMAND}`"
    )
